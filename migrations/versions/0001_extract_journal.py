"""Frozen Extract journal v1. No dependency on mutable application schema definitions."""

from alembic import op

revision = "0001_extract_journal"
down_revision = None
branch_labels = None
depends_on = None

TABLES = (
    "artifacts",
    "source_objects",
    "documents",
    "attempts",
    "attempt_artifacts",
    "page_observations",
    "mapping_units",
    "model_calls",
    "stage_events",
    "candidates",
)


def column(name: str, kind: str = "text", *, nullable: bool = False) -> str:
    sql_type = {"text": "TEXT", "integer": "INTEGER", "real": "REAL"}[kind]
    types = "'integer','real'" if kind == "real" else repr(kind)
    if nullable:
        types += ",'null'"
    return (
        f"{name} {sql_type} GENERATED ALWAYS AS (json_extract(record,'$.{name}')) STORED "
        f"CHECK(COALESCE(json_type(record,'$.{name}') IN ({types}),0))"
    )


def table(
    name: str, key: str, columns: tuple[str, ...], constraints: str = "", *, extra: str = ""
) -> None:
    op.get_bind().exec_driver_sql(
        f"CREATE TABLE {name} ({key} TEXT NOT NULL PRIMARY KEY "
        f"CHECK(json_extract(record,'$.{key}') IS {key}),"
        "record TEXT NOT NULL CHECK(json_valid(record) AND json_type(record)='object'),"
        + ",".join(columns)
        + ("," + extra if extra else "")
        + constraints
        + ")"
    )


def trigger(name: str, action: str, condition: str, message: str) -> None:
    op.get_bind().exec_driver_sql(
        f"CREATE TRIGGER {name} {action} WHEN {condition} "
        f"BEGIN SELECT RAISE(ABORT,'{message}'); END"
    )


def upgrade() -> None:
    table(
        "artifacts",
        "artifact_id",
        (
            column("content_sha256"),
            column("byte_count", "integer"),
            column("kind"),
            column("media_type"),
            column("internal_locator"),
        ),
        ",CHECK(byte_count>=0),CHECK(length(content_sha256)=64 AND "
        "content_sha256 NOT GLOB '*[^0-9a-f]*'),"
        "CHECK(internal_locator='objects/'||replace(artifact_id,'-','')||'/data'),"
        "UNIQUE(internal_locator),UNIQUE(artifact_id,content_sha256,byte_count,media_type)",
    )
    table(
        "source_objects",
        "content_sha256",
        (
            column("byte_count", "integer"),
            column("detected_media_type"),
            column("artifact_id"),
            column("page_count", "integer"),
        ),
        ",CHECK(byte_count BETWEEN 1 AND 20000000),CHECK(page_count BETWEEN 1 AND 10),"
        "CHECK(detected_media_type IN ('application/pdf','image/png','image/jpeg')),"
        "CHECK(detected_media_type='application/pdf' OR page_count=1),"
        "FOREIGN KEY(artifact_id,content_sha256,byte_count,detected_media_type) "
        "REFERENCES artifacts(artifact_id,content_sha256,byte_count,media_type)",
    )
    table(
        "documents",
        "document_id",
        (
            column("source_sha256"),
            column("original_filename"),
            column("created_at"),
        ),
        ",FOREIGN KEY(source_sha256) REFERENCES source_objects(content_sha256)",
    )
    table(
        "attempts",
        "attempt_id",
        (
            column("document_id"),
            column("retry_of_attempt_id", nullable=True),
            column("profile_id"),
            column("configuration_sha256"),
            column("state"),
            column("started_at", nullable=True),
            column("finished_at", nullable=True),
        ),
        ",UNIQUE(attempt_id,document_id),UNIQUE(attempt_id,candidate_id),"
        "FOREIGN KEY(document_id) REFERENCES documents(document_id),"
        "FOREIGN KEY(retry_of_attempt_id,document_id) REFERENCES attempts(attempt_id,document_id),"
        "FOREIGN KEY(candidate_id,attempt_id) REFERENCES candidates(candidate_id,attempt_id) "
        "DEFERRABLE INITIALLY DEFERRED,"
        "CHECK(retry_of_attempt_id IS NULL OR retry_of_attempt_id<>attempt_id),"
        "CHECK(state IN ('created','running','succeeded','failed','interrupted')),"
        "CHECK((state='succeeded')=(candidate_id IS NOT NULL)),"
        "CHECK((state IN ('succeeded','failed','interrupted'))=(finished_at IS NOT NULL)),"
        "CHECK((state='created' AND started_at IS NULL) OR state<>'created'),"
        "CHECK(state NOT IN ('running','succeeded') OR started_at IS NOT NULL),"
        "CHECK(started_at IS NULL OR julianday(started_at) IS NOT NULL),"
        "CHECK(finished_at IS NULL OR julianday(finished_at) IS NOT NULL),"
        "CHECK(started_at IS NULL OR finished_at IS NULL OR "
        "julianday(finished_at)>=julianday(started_at)),"
        "CHECK(COALESCE(json_type(record,'$.reason') IN ('object','null'),0)),"
        "CHECK((state IN ('failed','interrupted'))=(json_type(record,'$.reason')='object'))",
        extra="candidate_id TEXT",
    )
    op.get_bind().exec_driver_sql(
        "CREATE TABLE attempt_artifacts (attempt_id TEXT NOT NULL REFERENCES attempts(attempt_id),"
        "artifact_id TEXT NOT NULL REFERENCES artifacts(artifact_id),PRIMARY "
        "KEY(attempt_id,artifact_id))"
    )
    table(
        "page_observations",
        "observation_id",
        (
            column("attempt_id"),
            column("page_number", "integer"),
            column("state"),
        ),
        ",UNIQUE(attempt_id,page_number),UNIQUE(attempt_id,page_number,observation_id),"
        "CHECK(page_number BETWEEN 1 AND 10),CHECK(state IN "
        "('pending','observing','observed','failed')),"
        "FOREIGN KEY(attempt_id) REFERENCES attempts(attempt_id)",
    )
    table(
        "mapping_units",
        "unit_id",
        (
            column("attempt_id"),
            column("primary_page", "integer"),
            column("input_sha256"),
            column("state"),
        ),
        ",UNIQUE(unit_id,attempt_id),UNIQUE(unit_id,attempt_id,input_sha256),"
        "CHECK(state IN ('pending','mapping','mapped','failed')),"
        "FOREIGN KEY(attempt_id,primary_page) REFERENCES page_observations(attempt_id,page_number)",
    )
    table(
        "model_calls",
        "call_id",
        (
            column("unit_id"),
            column("call_number", "integer"),
            column("unit_input_sha256"),
            column("request_artifact_id"),
            column("response_artifact_id", nullable=True),
            column("duration", "real"),
            column("validation_error_kind", nullable=True),
        ),
        ",UNIQUE(unit_id,call_number),UNIQUE(attempt_id,unit_id,call_id),"
        "CHECK(call_number IN (1,2)),CHECK(duration BETWEEN 0 AND 1.7976931348623157e308),"
        "FOREIGN KEY(unit_id,attempt_id,unit_input_sha256) "
        "REFERENCES mapping_units(unit_id,attempt_id,input_sha256),"
        "FOREIGN KEY(attempt_id,request_artifact_id) REFERENCES "
        "attempt_artifacts(attempt_id,artifact_id),"
        "FOREIGN KEY(attempt_id,response_artifact_id) REFERENCES "
        "attempt_artifacts(attempt_id,artifact_id)",
        extra="attempt_id TEXT NOT NULL",
    )
    table(
        "stage_events",
        "event_id",
        (
            column("attempt_id"),
            column("sequence", "integer"),
            column("page_number", "integer", nullable=True),
            column("unit_id", nullable=True),
            column("call_id", nullable=True),
            column("elapsed_seconds", "real"),
        ),
        ",UNIQUE(attempt_id,sequence),CHECK(sequence>=0),"
        "CHECK(elapsed_seconds BETWEEN 0 AND 1.7976931348623157e308),"
        "CHECK(call_id IS NULL OR unit_id IS NOT NULL),"
        "FOREIGN KEY(attempt_id) REFERENCES attempts(attempt_id),"
        "FOREIGN KEY(attempt_id,page_number) REFERENCES page_observations(attempt_id,page_number),"
        "FOREIGN KEY(unit_id,attempt_id) REFERENCES mapping_units(unit_id,attempt_id),"
        "FOREIGN KEY(attempt_id,unit_id,call_id) REFERENCES "
        "model_calls(attempt_id,unit_id,call_id)",
    )
    table(
        "candidates",
        "candidate_id",
        (
            column("attempt_id"),
            column("candidate_artifact_id"),
            column("schema_version"),
        ),
        ",UNIQUE(attempt_id),UNIQUE(candidate_artifact_id),UNIQUE(candidate_id,attempt_id),"
        "CHECK(schema_version='extract-v1'),"
        "CHECK(COALESCE(json_type(record,'$.proposal_only')='true',0)),"
        "FOREIGN KEY(attempt_id,candidate_artifact_id) REFERENCES "
        "attempt_artifacts(attempt_id,artifact_id),"
        "FOREIGN KEY(attempt_id,candidate_id) REFERENCES attempts(attempt_id,candidate_id) "
        "DEFERRABLE INITIALLY DEFERRED",
    )

    for name in TABLES:
        trigger(
            f"{name}_immutable_delete", f"BEFORE DELETE ON {name}", "1", "journal rows are retained"
        )
        if name not in {"attempts", "page_observations", "mapping_units"}:
            trigger(
                f"{name}_immutable_update", f"BEFORE UPDATE ON {name}", "1", "immutable journal row"
            )
    trigger(
        "attempts_initial",
        "BEFORE INSERT ON attempts",
        "NEW.state<>'created'",
        "attempt must begin created",
    )
    trigger(
        "attempts_transition",
        "BEFORE UPDATE ON attempts",
        "NOT ("
        "(OLD.state='created' AND NEW.state='running') OR "
        "(OLD.state='running' AND NEW.state IN ('succeeded','failed','interrupted'))) OR "
        "OLD.attempt_id IS NOT NEW.attempt_id OR "
        "json_remove(OLD.record,'$.state','$.started_at','$.finished_at','$.reason') IS NOT "
        "json_remove(NEW.record,'$.state','$.started_at','$.finished_at','$.reason') OR "
        "(OLD.started_at IS NOT NULL AND OLD.started_at IS NOT NEW.started_at)",
        "invalid attempt transition",
    )
    for name, initial, active, terminal, identity in (
        ("page_observations", "pending", "observing", "observed", "observation_id"),
        ("mapping_units", "pending", "mapping", "mapped", "unit_id"),
    ):
        trigger(
            f"{name}_initial",
            f"BEFORE INSERT ON {name}",
            f"NEW.state<>'{initial}'",
            "invalid initial state",
        )
        fixed = (
            "OLD.page_number IS NOT NEW.page_number"
            if name == "page_observations"
            else "json_remove(OLD.record,'$.state','$.error') IS NOT "
            "json_remove(NEW.record,'$.state','$.error')"
        )
        trigger(
            f"{name}_transition",
            f"BEFORE UPDATE ON {name}",
            f"NOT ("
            f"(OLD.state='{initial}' AND NEW.state='{active}') OR "
            f"(OLD.state='{active}' AND NEW.state IN ('{terminal}','failed'))) OR "
            f"OLD.{identity} IS NOT NEW.{identity} OR "
            f"OLD.attempt_id IS NOT NEW.attempt_id OR {fixed}",
            "invalid child transition",
        )
    for name in (
        "page_observations",
        "mapping_units",
        "model_calls",
        "attempt_artifacts",
        "candidates",
    ):
        trigger(
            f"{name}_active_insert",
            f"BEFORE INSERT ON {name}",
            "COALESCE((SELECT state FROM attempts WHERE attempt_id=NEW.attempt_id),'')<>'running'",
            "attempt is not running",
        )
        if name in {"page_observations", "mapping_units"}:
            trigger(
                f"{name}_active_update",
                f"BEFORE UPDATE ON {name}",
                "COALESCE((SELECT state FROM attempts WHERE "
                "attempt_id=NEW.attempt_id),'')<>'running'",
                "attempt is not running",
            )
    # Originals are linked when a created attempt is recorded, before its first transition.
    op.get_bind().exec_driver_sql("DROP TRIGGER attempt_artifacts_active_insert")
    trigger(
        "attempt_artifacts_active_insert",
        "BEFORE INSERT ON attempt_artifacts",
        "COALESCE((SELECT state FROM attempts WHERE attempt_id=NEW.attempt_id),'') "
        "NOT IN ('created','running')",
        "attempt is terminal",
    )
    trigger(
        "attempt_artifacts_owner",
        "BEFORE INSERT ON attempt_artifacts",
        "(SELECT kind FROM artifacts WHERE artifact_id=NEW.artifact_id)<>'original' AND EXISTS("
        "SELECT 1 FROM attempt_artifacts WHERE artifact_id=NEW.artifact_id "
        "AND attempt_id<>NEW.attempt_id)",
        "artifact belongs to another attempt",
    )
    trigger(
        "source_original",
        "BEFORE INSERT ON source_objects",
        "(SELECT kind FROM artifacts WHERE artifact_id=NEW.artifact_id)<>'original'",
        "source needs original",
    )
    trigger(
        "attempt_original_scope",
        "BEFORE INSERT ON attempt_artifacts",
        "(SELECT kind FROM artifacts WHERE artifact_id=NEW.artifact_id)='original' AND "
        "NEW.artifact_id IS NOT (SELECT s.artifact_id FROM attempts a "
        "JOIN documents d USING(document_id) JOIN source_objects s "
        "ON s.content_sha256=d.source_sha256 WHERE a.attempt_id=NEW.attempt_id)",
        "original belongs to another source",
    )
    for action in ("INSERT", "UPDATE"):
        trigger(
            f"unit_page_scope_{action.lower()}",
            f"BEFORE {action} ON mapping_units",
            "EXISTS(SELECT 1 FROM json_each(NEW.record,'$.page_numbers') e WHERE NOT EXISTS("
            "SELECT 1 FROM page_observations p WHERE p.attempt_id=NEW.attempt_id "
            "AND p.page_number=e.value))",
            "unit page is outside its attempt",
        )
    for name, error_key in (
        ("attempts", "reason"),
        ("page_observations", "error"),
        ("mapping_units", "error"),
        ("model_calls", "error"),
        ("stage_events", "error"),
    ):
        for action in ("INSERT", "UPDATE"):
            path = f"$.{error_key}"
            trigger(
                f"{name}_error_scope_{action.lower()}",
                f"BEFORE {action} ON {name}",
                f"(json_extract(NEW.record,'{path}.attempt_id') IS NOT NULL AND "
                f"json_extract(NEW.record,'{path}.attempt_id')<>NEW.attempt_id) OR "
                f"(json_extract(NEW.record,'{path}.document_id') IS NOT NULL AND "
                f"json_extract(NEW.record,'{path}.document_id') IS NOT "
                "(SELECT document_id FROM attempts WHERE attempt_id=NEW.attempt_id))",
                "error belongs to another attempt or document",
            )
    trigger(
        "page_source_bounds",
        "BEFORE INSERT ON page_observations",
        "NEW.page_number>(SELECT s.page_count FROM attempts a JOIN documents d USING(document_id) "
        "JOIN source_objects s ON s.content_sha256=d.source_sha256 WHERE "
        "a.attempt_id=NEW.attempt_id)",
        "page exceeds accepted source",
    )
    for action in ("INSERT", "UPDATE"):
        trigger(
            f"page_artifact_scope_{action.lower()}",
            f"BEFORE {action} ON page_observations",
            "EXISTS(SELECT 1 FROM json_each(NEW.record,'$.source_artifact_ids') e WHERE NOT EXISTS("
            "SELECT 1 FROM attempt_artifacts aa WHERE "
            "aa.attempt_id=NEW.attempt_id AND aa.artifact_id=e.value))",
            "foreign page artifact",
        )
    trigger(
        "model_calls_mapping",
        "BEFORE INSERT ON model_calls",
        "COALESCE((SELECT state FROM mapping_units WHERE unit_id=NEW.unit_id),'')<>'mapping'",
        "unit is not mapping",
    )
    trigger(
        "model_calls_repair",
        "BEFORE INSERT ON model_calls",
        "NEW.call_number=2 AND NOT EXISTS("
        "SELECT 1 FROM model_calls WHERE unit_id=NEW.unit_id AND call_number=1 "
        "AND validation_error_kind IN ('syntax','schema'))",
        "repair is not eligible",
    )
    trigger(
        "candidate_complete",
        "BEFORE INSERT ON candidates",
        "(SELECT count(*) FROM page_observations WHERE "
        "attempt_id=NEW.attempt_id AND state='observed') "
        "<>(SELECT s.page_count FROM attempts a JOIN documents d "
        "USING(document_id) JOIN source_objects s "
        "ON s.content_sha256=d.source_sha256 WHERE a.attempt_id=NEW.attempt_id) OR NOT EXISTS("
        "SELECT 1 FROM mapping_units WHERE attempt_id=NEW.attempt_id) OR EXISTS("
        "SELECT 1 FROM mapping_units WHERE attempt_id=NEW.attempt_id AND state<>'mapped') OR "
        "NOT EXISTS(SELECT 1 FROM artifacts WHERE artifact_id=NEW.candidate_artifact_id "
        "AND kind='candidate' AND media_type='application/json')",
        "candidate is incomplete",
    )


def downgrade() -> None:
    connection = op.get_bind()
    if any(
        connection.exec_driver_sql(f"SELECT count(*) FROM {name}").scalar_one() for name in TABLES
    ):
        raise RuntimeError("Cannot downgrade a nonempty journal; preserve its history")
    for name in reversed(TABLES):
        connection.exec_driver_sql(f"DROP TABLE {name}")
