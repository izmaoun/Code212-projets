CREATE TABLE project (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL,
  repository_url text NOT NULL
);
CREATE TABLE submission (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  project_id bigint NOT NULL REFERENCES project,
  version text NOT NULL,
  commit_sha varchar(40) NOT NULL,
  commit_at timestamptz NOT NULL,
  status text NOT NULL CHECK (status IN ('VERIFYING','TO_FIX','VERIFIED','DEPLOYING','READY','DEPLOY_FAILED')),
  build_number bigint,
  image_digest text,
  image_repository text,
  provenance_at timestamptz,
  approved_digest text,
  approver text,
  deployed_digest text,
  config_revision text,
  healthy boolean,
  analysis_passed boolean,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  UNIQUE(project_id, commit_sha)
);
CREATE TABLE revision_event (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  submission_id bigint NOT NULL REFERENCES submission,
  event_type text NOT NULL,
  commit_sha varchar(40) NOT NULL,
  build_number bigint,
  image_digest text,
  occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX revision_event_submission ON revision_event (submission_id, id);
CREATE TABLE product_label (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  submission_id bigint NOT NULL UNIQUE REFERENCES submission,
  commit_sha varchar(40) NOT NULL,
  image_digest text NOT NULL,
  decision text NOT NULL,
  validator text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABL demo_invalid (id integer);
