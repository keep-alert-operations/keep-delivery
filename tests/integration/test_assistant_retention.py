"""Requirements: REV-79; assistant 9 (R3); system completion 19 (assistant-chat row).

The operating team's chat retention: the exact statement in the OpenShift runbook,
run as the NOLOGIN role ``keep_assistant_retention`` (A16), deletes chats whose last
activity is more than 30 days old together with their messages and proposals, keeps
recent chats, and the role can do nothing else.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from uuid import uuid4

import psycopg
import pytest

pytestmark = pytest.mark.integration

RUNBOOK = Path(__file__).resolve().parents[2] / "docs/runbooks/openshift.md"


def runbook_statement():
    blocks = re.findall(r"```sql\n(.*?)```", RUNBOOK.read_text(encoding="utf-8"), re.DOTALL)
    (block,) = [block for block in blocks if "assistant_chats" in block]
    return block


def principal(conn):
    identifier = uuid4()
    conn.execute(
        """INSERT INTO principals(id,directory_source,object_id,kind,display_name,eligible)
        VALUES(%s,'test',%s,'user','Retention test user',true)""",
        (identifier, str(identifier)),
    )
    return identifier


def chat(conn, tenant, owner, age_days):
    chat_id, message_id = uuid4(), uuid4()
    conn.execute(
        """INSERT INTO assistant_chats(id,tenant_id,principal_id,title,created_at,updated_at)
        VALUES(%s,%s,%s,'Chat',now()-make_interval(days=>%s),now()-make_interval(days=>%s))""",
        (chat_id, tenant, owner, age_days + 1, age_days),
    )
    conn.execute(
        """INSERT INTO assistant_messages(id,tenant_id,chat_id,seq,role,body,created_at)
        VALUES(%s,%s,%s,0,'user','{"text":"hello"}',now()-make_interval(days=>%s))""",
        (message_id, tenant, chat_id, age_days),
    )
    conn.execute(
        """INSERT INTO assistant_proposals(id,tenant_id,chat_id,message_id,principal_id,state,
          title,items,created_at,expires_at)
        VALUES(%s,%s,%s,%s,%s,'cancelled','Change','{"items":[]}',
          now()-make_interval(days=>%s),now()-make_interval(days=>%s)+interval '1 hour')""",
        (uuid4(), tenant, chat_id, message_id, owner, age_days, age_days),
    )
    return chat_id


def counts(conn, chat_id):
    return tuple(
        conn.execute(f"SELECT count(*) AS n FROM {table} WHERE chat_id=%s", (chat_id,)).fetchone()[
            "n"
        ]
        for table in ("assistant_messages", "assistant_proposals")
    ) + (
        conn.execute(
            "SELECT count(*) AS n FROM assistant_chats WHERE id=%s", (chat_id,)
        ).fetchone()["n"],
    )


def test_runbook_retention_deletes_old_chats_as_the_retention_role(real_db, tenant):
    """Requirements: REV-79; assistant 9 (A16, the runbook statement as that role)."""
    with real_db.transaction() as conn:
        owner = principal(conn)
        old = chat(conn, tenant, owner, 31)
        recent = chat(conn, tenant, owner, 29)
    statement = runbook_statement()
    assert "SET ROLE keep_assistant_retention" in statement
    # A separate session, as the team's login would run it; SET ROLE must not leak
    # into the shared pool.
    with psycopg.connect(os.environ["KEEP_TEST_DATABASE_URL"], autocommit=True) as session:
        session.execute(statement)
        assert session.execute("SELECT current_user").fetchone()[0] == "keep_assistant_retention"
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            session.execute("UPDATE assistant_chats SET title='x' WHERE id=%s", (recent,))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            session.execute("SELECT count(*) FROM alerts")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            session.execute("SELECT count(*) FROM alert_activity")
    with real_db.transaction() as conn:
        assert counts(conn, old) == (0, 0, 0)
        assert counts(conn, recent) == (1, 1, 1)
