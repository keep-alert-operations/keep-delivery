"""Fake model endpoint for the local Keep assistant (REV-79) and its review service (REV-82).

Speaks both APIs the assistant can be configured for, so a local stack can run the
assistant without a real model:

- the OpenAI chat-completions API: ``POST .../chat/completions`` (set
  ``KEEP_ASSISTANT_PROVIDER=openai``);
- the Anthropic messages API: ``POST .../v1/messages`` (``KEEP_ASSISTANT_PROVIDER=anthropic``).

``KEEP_ASSISTANT_URL`` is ``http://127.0.0.1:58093/v1`` for OpenAI (its SDK appends
``/chat/completions``) and ``http://127.0.0.1:58093`` for Anthropic (its SDK appends
``/v1/messages``); ``local_identity.py environment`` sets them when
``KEEP_LOCAL_ASSISTANT_PROVIDER`` names a provider. Replies are scripted and
stateless: each request is answered from the latest user message and the tool results
that followed it in the same request, like a real model would see them.

- "assign 4 firing alerts to me" (any count from 1 to 20; "assign firing alerts to me"
  means 4): searches with ``display_status == "firing"`` (firing with no owner, the
  Feed's Firing), then proposes
  assigning the first N alerts found to the signed-in user (their person ID is read
  from the system prompt), then says the change waits for approval.
- "assign them to me" (also "it", "these" or "the selected alerts", REV-80): proposes
  assigning the alerts selected in the list with ``alert_ids: ["selected"]``; without a
  selection it asks which alerts.
- "how many ... firing": counts firing alerts and answers with the number.
- "remember that my services are payments-api and checkout-api" (any "my ..." with names
  after "is", "are" or "means"; also "from now on"): remembers the word. "forget my
  services" forgets it. The check that the message really asks for it is scripted too.
- A new chat is named "Fake name: " and the first words of its first message (REV-84).
- A message containing ``fake:down`` answers HTTP 503, ``fake:slow`` waits 75 seconds
  first (longer than one model call may take), and ``fake:malformed`` answers 200 with
  a body that is not the API's shape. They exercise the panel's failure states.
- Anything else gets a short plain-text answer naming the phrases above.

The review service sends whole chats, answered by the tool it offers:

- problems: each new message containing ``fake:wrong`` is reported as one fixed problem,
  by its number once it is listed. Other chats have none.
- habits: "my services are payments-api and checkout-api" said in two chats, with or
  without "remember", is reported as what that word means.

Only tools the request offers are called: a viewer (who is offered no propose tools)
gets an answer saying the change needs edit access. Each request prints one JSON line
with the path, the API, the scripted action and the status, never message text, tool
arguments or keys. The endpoint accepts any key.

Run it next to the local API (port 58092 is the mock ADAPI):

    .venv/Scripts/python.exe scripts/local_assistant_model.py --port 58093
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

DEFAULT_PORT = 58093
DEFAULT_COUNT = 4
MAX_COUNT = 20
SLOW_SECONDS = 75
UNASSIGNED_FIRING = 'display_status == "firing"'
FIRING = 'status == "firing"'
PERSON = re.compile(r"person ID ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
ASSIGN = re.compile(
    r"\bassign\b(?:\s+(?:the\s+)?(\d+))?.*\bfiring\b.*\bme\b", re.IGNORECASE | re.DOTALL
)
ASSIGN_SELECTED = re.compile(
    r"\bassign\s+(?:it|them|these|the\s+selected\s+alerts?)\s+to\s+me\b", re.IGNORECASE
)
WORD = re.compile(
    r"\b(my [a-z]+) (?:is|are|means?) ([\w-]+(?:(?:, (?:and )?| and )[\w-]+)*)", re.IGNORECASE
)
REMEMBER = re.compile(r"\b(?:remember|from now on)\b", re.IGNORECASE)
FORGET = re.compile(r"\bforget (my [a-z]+)\b", re.IGNORECASE)
NEW_MESSAGE = re.compile(
    r"^\[(M\d+) new,.*?\]\nUser: (.*?)(?=^\[M\d+ |\Z)", re.MULTILINE | re.DOTALL
)
OWN_MESSAGE = re.compile(r"^\[(C(\d+)M\d+), .*?\] (.*)$", re.MULTILINE)
LISTED = re.compile(r"^#(\d+) \(\w+, \w+\) (.*)$", re.MULTILINE)
PROBLEM = {
    "type": "misunderstood",
    "wrong": "Asked for unowned alerts, it also counted resolved ones.",
    "needs_fixing": "“Unowned” should mean firing alerts with no owner.",
    "example": "Asked how many alerts have no owner. It searched by owner only, with no "
    "status filter, and answered 14 instead of 9.",
}
HELP = (
    "This is Keep's local fake model, so it understands only a few requests. Try "
    '"assign 4 firing alerts to me" or "how many alerts are firing?".'
)


# Conversation, read the same way from both APIs ------------------------------------


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") if isinstance(block, dict) else str(block) for block in content
        )
    return ""


def _result(content):
    """A tool result as keep-api sends it: ``{"tool", "data"}`` or ``{"tool", "error"}``."""
    try:
        value = json.loads(_text_of(content))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def conversation(api, body):
    """(system text, events): events are ``("user", text)`` or ``("result", dict)``."""
    events = []
    if api == "openai":
        system = ""
        for message in body.get("messages") or ():
            role = message.get("role")
            if role == "system":
                system += _text_of(message.get("content"))
            elif role == "user":
                events.append(("user", _text_of(message.get("content"))))
            elif role == "tool":
                events.append(("result", _result(message.get("content"))))
        return system, events
    system = _text_of(body.get("system"))
    for message in body.get("messages") or ():
        if message.get("role") != "user":
            continue
        content = message.get("content")
        if isinstance(content, str):
            events.append(("user", content))
            continue
        for block in content or ():
            if block.get("type") == "text":
                events.append(("user", block.get("text", "")))
            elif block.get("type") == "tool_result":
                events.append(("result", _result(block.get("content"))))
    return system, events


def this_turn(events):
    """(latest user text, {tool name: result}) for the tool results after that text."""
    latest, results = "", {}
    for kind, value in events:
        if kind == "user":
            latest, results = value, {}
        elif value.get("tool"):
            results[value["tool"]] = value
    return latest, results


# The script ----------------------------------------------------------------------


def text(value, action):
    return {"text": value, "tools": [], "action": action}


def call(name, arguments, action):
    return {"text": "", "tools": [{"name": name, "arguments": arguments}], "action": action}


def decide(system, events, offered):
    """One scripted reply: ``{"text", "tools", "action"}`` or a failure marker."""
    latest, results = this_turn(events)
    # Before the markers: these calls carry the text of whole chats.
    if scripted := next((SCRIPTS[name] for name in SCRIPTS if name in offered), None):
        return scripted(latest)
    lowered = latest.lower()
    if "fake:down" in lowered:
        return {"status": 503, "action": "down"}
    if "fake:malformed" in lowered:
        return {"malformed": True, "action": "malformed"}
    if "fake:slow" in lowered:
        return {"delay": SLOW_SECONDS, **text("That took a while.", "slow")}

    if ASSIGN_SELECTED.search(latest):
        return assign(system, results, offered, selected=True)
    match = ASSIGN.search(latest)
    if match:
        count = min(MAX_COUNT, max(1, int(match.group(1) or DEFAULT_COUNT)))
        return assign(system, results, offered, count)
    if "remember" in offered and (REMEMBER.search(latest) and WORD.search(latest)):
        if results.get("remember"):
            return text("I'll read it that way from now on.", "remember-done")
        return call("remember", {**word_habit(latest), "request": latest[:400]}, "remember")
    if "forget" in offered and (match := FORGET.search(latest)):
        if results.get("forget"):
            return text("Done.", "forget-done")
        return call(
            "forget",
            {"what": "word", "word": match.group(1), "request": match.group(0)},
            "forget",
        )
    if "how many" in lowered and "firing" in lowered:
        return count_firing(results, offered)
    return text(HELP, "help")


def word_habit(message):
    word, names = WORD.search(message).groups()
    return {"what": "word", "word": word, "names": re.split(r", (?:and )?| and ", names)}


def verdict(message):
    """The check before anything is remembered or forgotten."""
    message = message.partition("\n<remembered>")[0]
    asks = {"remember": bool(REMEMBER.search(message)), "forget": bool(FORGET.search(message))}
    return call("verdict", asks, "verdict")


def chat_name(question):
    """The assistant's name for a new chat: not the message, so that a screen shows which of
    the two it got."""
    message = question.removeprefix("<message>\n").partition("\n</message>")[0]
    return call("name_chat", {"name": "Fake name: " + " ".join(message.split()[:4])}, "name")


def report_problems(question):
    """The review service's first call: the new messages that say ``fake:wrong``."""
    listed, _, chat = question.partition("\n\nThe chat.")
    wrong = [label for label, said in NEW_MESSAGE.findall(chat) if "fake:wrong" in said.lower()]
    known = [int(number) for number, said in LISTED.findall(listed) if PROBLEM["wrong"] in said]
    entry = {"messages": wrong, **({"known": known[0]} if known else PROBLEM)}
    answer = {"checked": [], "problems": [entry] if wrong else []}
    return call("report_problems", answer, "problems")


def report_habits(question):
    """Its second call: a word of the user's explained in two chats."""
    said = {}
    for label, chat, message in OWN_MESSAGE.findall(question):
        if WORD.search(message):
            habit = word_habit(message)
            said.setdefault(habit["word"].lower(), []).append((label, chat, habit))
    habits = [
        {**found[-1][2], "messages": [label for label, _, _ in found]}
        for found in said.values()
        if len({chat for _, chat, _ in found}) > 1
    ]
    return call("report_habits", {"habits": habits}, "habits")


SCRIPTS = {
    "verdict": verdict,
    "name_chat": chat_name,
    "report_problems": report_problems,
    "report_habits": report_habits,
    "match_entries": lambda _: call("match_entries", {"matches": []}, "matches"),
    "rewrite_entries": lambda _: call("rewrite_entries", {"entries": []}, "rewrites"),
}


def assign(system, results, offered, count=0, selected=False):
    if "propose_alert_assign" not in offered:
        return text(
            "Assigning alerts needs edit access in this tenant. A tenant admin can grant it.",
            "assign-refused",
        )
    proposed = results.get("propose_alert_assign")
    if proposed is not None:
        if proposed.get("error"):
            if selected and "No alerts are selected" in str(proposed["error"]):
                return text("Which alerts do you mean?", "assign-ask")
            return text(
                "I couldn't prepare that change: " + str(proposed["error"]), "assign-failed"
            )
        return text(
            "I prepared the change below. Nothing changes until you approve it.", "assign-done"
        )
    me = PERSON.search(system)
    if me is None:
        return text("I couldn't tell who you are, so I prepared nothing.", "assign-no-user")
    if selected:
        return call(
            "propose_alert_assign",
            {"alert_ids": ["selected"], "assignee_id": me.group(1)},
            "assign-selected",
        )
    found = results.get("search_alerts")
    if found is None:
        if "search_alerts" not in offered:
            return text(HELP, "help")
        return call("search_alerts", {"cel": UNASSIGNED_FIRING, "limit": count}, "assign-search")
    alerts = ((found.get("data") or {}).get("alerts") or [])[:count]
    if not alerts:
        return text("I found no firing alerts without an owner.", "assign-none")
    return call(
        "propose_alert_assign",
        {"alert_ids": [alert["id"] for alert in alerts], "assignee_id": me.group(1)},
        "assign-propose",
    )


def count_firing(results, offered):
    counted = results.get("count_alerts")
    if counted is None:
        if "count_alerts" not in offered:
            return text(HELP, "help")
        return call("count_alerts", {"cel": FIRING}, "count")
    if counted.get("error"):
        return text("I couldn't count them: " + str(counted["error"]), "count-failed")
    number = (counted.get("data") or {}).get("count")
    return text(f"{number} alerts are firing right now.", "count-done")


# Wire formats --------------------------------------------------------------------


def openai_body(reply, model):
    calls = [
        {
            "id": "call_" + uuid4().hex[:12],
            "type": "function",
            "function": {
                "name": tool["name"],
                "arguments": json.dumps(tool["arguments"], separators=(",", ":")),
            },
        }
        for tool in reply["tools"]
    ]
    message = {"role": "assistant", "content": reply["text"] or None}
    if calls:
        message["tool_calls"] = calls
    return {
        "id": "chatcmpl-" + uuid4().hex[:12],
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "finish_reason": "tool_calls" if calls else "stop",
                "message": message,
                "logprobs": None,
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


def anthropic_body(reply, model):
    content = [{"type": "text", "text": reply["text"]}] if reply["text"] else []
    content += [
        {
            "type": "tool_use",
            "id": "toolu_" + uuid4().hex[:12],
            "name": tool["name"],
            "input": tool["arguments"],
        }
        for tool in reply["tools"]
    ]
    return {
        "id": "msg_" + uuid4().hex[:12],
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": "tool_use" if reply["tools"] else "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def offered_tools(api, body):
    names = set()
    for tool in body.get("tools") or ():
        name = tool.get("function", {}).get("name") if api == "openai" else tool.get("name")
        if name:
            names.add(name)
    return names


class Handler(BaseHTTPRequestHandler):
    server_version = "keep-local-assistant-model"

    def log_message(self, *args):
        return

    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass  # the client gave up waiting

    def do_GET(self):
        self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path.endswith("/chat/completions"):
            api = "openai"
        elif path.endswith("/v1/messages"):
            api = "anthropic"
        else:
            print(json.dumps({"path": path, "status": 404}), flush=True)
            return self._send(404, {"error": {"message": "unknown path"}})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            print(json.dumps({"path": path, "api": api, "status": 400}), flush=True)
            return self._send(400, {"error": {"message": "invalid JSON"}})
        started = time.monotonic()
        system, events = conversation(api, body)
        reply = decide(system, events, offered_tools(api, body))
        if reply.get("delay"):
            time.sleep(reply["delay"])
        if reply.get("status"):
            status, payload = reply["status"], {"error": {"message": "fake model unavailable"}}
        elif reply.get("malformed"):
            status, payload = 200, {"unexpected": True}
        else:
            model = body.get("model") or "fake"
            status = 200
            payload = openai_body(reply, model) if api == "openai" else anthropic_body(reply, model)
        print(
            json.dumps(
                {
                    "path": path,
                    "api": api,
                    "action": reply["action"],
                    "status": status,
                    "ms": round((time.monotonic() - started) * 1000),
                }
            ),
            flush=True,
        )
        self._send(status, payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    print(json.dumps({"listening": f"http://{args.host}:{args.port}"}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
