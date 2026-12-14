"""Short-lived transactions for local SQLite and PostgreSQL."""

from contextlib import closing, contextmanager

from app.storage.evaluations import _connect, _is_postgres


class Session:
    def __init__(self, conn):
        self.conn = conn
        self.postgres = _is_postgres(conn)

    def execute(self, statement, params=()):
        if self.postgres:
            statement = statement.replace("?", "%s")
        return self.conn.execute(statement, params)


@contextmanager
def transaction(*, write=False):
    with closing(_connect()) as connection, connection:
        db = Session(connection)
        if write:
            if db.postgres:
                db.execute("SELECT pg_advisory_xact_lock(71923110)")
            else:
                db.execute("BEGIN IMMEDIATE")
        yield db


def migrate():
    from app.storage.evaluations import _legacy_schema

    with transaction(write=True) as db:
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY)")
        versions = {row["version"] for row in db.execute("SELECT version FROM schema_migrations")}
        if versions - {1, 2, 3, 4, 5, 6}:
            raise RuntimeError("Database requires a newer Cognis version")
        if 1 not in versions:
            _legacy_schema(db.conn)
            db.execute("INSERT INTO schema_migrations VALUES (1)")
        if 2 not in versions:
            db.execute("""CREATE TABLE assessment_jobs (
                id TEXT PRIMARY KEY, tenant TEXT NOT NULL, target TEXT NOT NULL, suite TEXT NOT NULL,
                plan TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
                started TEXT, ended TEXT, deadline DOUBLE PRECISION, lease TEXT, expires DOUBLE PRECISION,
                summary TEXT, parent TEXT)""")
            db.execute("CREATE INDEX jobs_tenant_created ON assessment_jobs(tenant, created, id)")
            db.execute("""CREATE TABLE assessment_checks (
                job TEXT NOT NULL REFERENCES assessment_jobs(id) ON DELETE CASCADE, check_id TEXT NOT NULL,
                outcome TEXT NOT NULL, severity TEXT NOT NULL, category TEXT NOT NULL, result TEXT NOT NULL,
                PRIMARY KEY(job,check_id))""")
            db.execute("""CREATE TABLE assessment_events (
                job TEXT NOT NULL REFERENCES assessment_jobs(id) ON DELETE CASCADE,
                seq INTEGER NOT NULL, stamp TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL,
                PRIMARY KEY(job,seq))""")
            db.execute("INSERT INTO schema_migrations VALUES (2)")

        if 3 not in versions:
            db.execute("""CREATE TABLE inference_preferences (tenant TEXT NOT NULL,provider TEXT NOT NULL,
                enabled INTEGER NOT NULL,priority INTEGER NOT NULL,budget INTEGER NOT NULL,PRIMARY KEY(tenant,provider))""")
            db.execute("""CREATE TABLE inference_attempts (id TEXT PRIMARY KEY,request_id TEXT NOT NULL,
                tenant TEXT NOT NULL,job TEXT NOT NULL REFERENCES assessment_jobs(id) ON DELETE CASCADE,
                provider TEXT NOT NULL,stamp TEXT NOT NULL,status TEXT NOT NULL,latency DOUBLE PRECISION,reason TEXT)""")
            db.execute("CREATE INDEX inference_day ON inference_attempts(provider,stamp)")
            db.execute("INSERT INTO schema_migrations VALUES (3)")

        if 4 not in versions:
            db.execute("ALTER TABLE assessment_jobs ADD COLUMN target_version TEXT")
            db.execute("""UPDATE assessment_jobs SET target_version=CASE target WHEN 'baseline' THEN '1.0'
                WHEN 'improved' THEN '1.1' WHEN 'resilience' THEN '1.1-resilience' ELSE 'unknown' END""")
            db.execute("ALTER TABLE assessment_jobs ADD COLUMN report_digest TEXT")
            db.execute("CREATE INDEX jobs_parent ON assessment_jobs(tenant,parent)")
            db.execute("CREATE INDEX checks_outcome ON assessment_checks(outcome,job)")
            db.execute("CREATE INDEX jobs_queue ON assessment_jobs(state,expires,created)")
            db.execute("INSERT INTO schema_migrations VALUES (4)")

        if 5 not in versions:
            db.execute("""CREATE TABLE daily_usage (day TEXT NOT NULL,provider TEXT NOT NULL,
                tenant TEXT NOT NULL, attempts INTEGER NOT NULL, PRIMARY KEY(day,provider,tenant))""")
            db.execute("""INSERT INTO daily_usage SELECT substr(stamp,1,10),provider,tenant,COUNT(*)
                FROM inference_attempts GROUP BY substr(stamp,1,10),provider,tenant""")
            db.execute("INSERT INTO schema_migrations VALUES (5)")

        if 6 not in versions:
            db.execute("""CREATE TABLE saved_reviews (
                id TEXT PRIMARY KEY, tenant TEXT NOT NULL, created TEXT NOT NULL, report TEXT NOT NULL)""")
            db.execute("CREATE INDEX reviews_tenant_created ON saved_reviews(tenant,created,id)")
            db.execute("INSERT INTO schema_migrations VALUES (6)")
