import { test, expect } from "@playwright/test";
import path from "node:path";

test("ZIP intake, downloads and rejection", async ({ page }) => {
  await page.goto("/#New%20investigation");
  await page.getByText("Upload ZIP").click();
  const input = page.locator("input[type=file]");
  await input.setInputFiles({
    name: "invalid.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("bad"),
  });
  await page.getByText("Inspect sources").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Invalid archive",
  );
  await input.setInputFiles(
    path.resolve("../../artifacts/bundles/06-schema.zip"),
  );
  await page.getByText("Inspect sources").click();
  await expect(page.getByText("schemas/contract.json")).toBeVisible();
  await page.getByText("Start investigation").click();
  await expect(
    page.getByText(/Producer and consumer data contracts diverged/).first(),
  ).toBeVisible();
  for (const link of ["Package JSON", "Markdown", "Trace", "Usage"]) {
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("link", { name: link, exact: true }).click(),
    ]);
    expect(await file.failure()).toBeNull();
  }
  await page.getByRole("link", { name: "Review", exact: true }).click();
  await page.getByLabel("Reviewer").fill("QA");
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(page.getByText("Rejected", { exact: true })).toBeVisible();
});

test("overview, mobile and review workflow", async ({ page }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Incident overview" }),
  ).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  for (const width of [1440, 1280, 1024, 768, 375, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({
      path: info.outputPath("overview" + width + ".png"),
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
  await page.getByText("New investigation", { exact: true }).click();
  await page.getByRole("button", { name: /Order ingestion stalled/ }).click();
  await expect(page.getByText(/Detected sources/)).toBeVisible();
  await page.getByText("Start investigation").click();
  await expect(page.getByRole("heading", { name: "Root cause" })).toBeVisible();
  await page.setViewportSize({ width: 1366, height: 880 });
  await page.screenshot({ path: info.outputPath("case.png") });
  await page.getByRole("button", { name: /EV-1-/ }).first().click();
  await expect(page.locator("dialog pre")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByText("Review recommendation").click();
  await page.getByLabel("Reviewer").fill("QA");
  await page
    .getByRole("button", { name: "Request more investigation" })
    .click();
  await expect(page.getByLabel("Run", { exact: true })).toHaveValue("2");
  await page.getByText("Review recommendation").click();
  await page.getByLabel("Reviewer").fill("QA");
  await page.getByRole("button", { name: "Approve recommendation" }).click();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();
  await expect(page.getByText("PROPOSED — NOT APPLIED")).toBeVisible();
  expect(errors).toEqual([]);
});

test("manual signal", async ({ page }) => {
  await page.goto("/#New%20investigation");
  await page.getByText("Manual signal").click();
  await page.getByLabel("Incident name").fill("Unknown signal");
  await page.getByLabel("Abnormal signal").fill("Unusual readings");
  await page.getByText("Inspect signal").click();
  await page.getByText("Start investigation").click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
});

test("Airflow tab UI, select styling, mocked happy path and provenance", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  // 1. Unconfigured Airflow state clears selection cleanly and shows read-only notice.
  await page.route("**/api/connectors/airflow/health", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ configured: false, status: "unconfigured" }),
    });
  });

  await page.goto("/#New%20investigation");
  await page.getByRole("button", { name: "Airflow" }).click();
  await expect(
    page.getByText(/GET-only, credentials stay server-side/),
  ).toBeVisible();

  const dagSelect = page.getByLabel("DAG");
  const borderWidth = await dagSelect.evaluate(
    (el) => parseFloat(getComputedStyle(el).borderTopWidth),
  );
  const borderRadius = await dagSelect.evaluate(
    (el) => parseFloat(getComputedStyle(el).borderTopLeftRadius),
  );
  expect(borderWidth).toBeGreaterThanOrEqual(1);
  expect(borderRadius).toBeGreaterThanOrEqual(6);

  await page
    .getByRole("button", { name: "Check connection and load DAGs" })
    .click();
  await expect(page.getByText("Not configured", { exact: true })).toBeVisible();
  await expect(dagSelect).toBeDisabled();

  // 2. Healthy Airflow happy path with mocked DAGs, runs, intake, and provenance view.
  await page.route("**/api/connectors/airflow/health", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        configured: true,
        status: "healthy",
        metadatabase: { status: "healthy" },
        scheduler: { status: "healthy" },
      }),
    });
  });
  await page.route("**/api/connectors/airflow/dags", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([{ dag_id: "etl_order_ingestion_dag" }]),
    });
  });
  await page.route(
    "**/api/connectors/airflow/dags/etl_order_ingestion_dag/runs",
    async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          { dag_run_id: "manual__2026-12-23T10:00:00Z", state: "failed" },
        ]),
      });
    },
  );
  const mockItem = {
    id: "INC-AF0001",
    name: "Airflow DAG etl_order_ingestion_dag failure",
    signal: "Task load_orders failed with HTTP 422",
    component: "etl_order_ingestion_dag",
    created_at: "2026-12-23T10:05:00Z",
    origin: "airflow",
    run: 1,
    state: "pending_approval",
    severity: "high",
    classification: "real_incident",
    domain: "data_pipeline",
    confidence: 0.82,
    sources: [
      {
        kind: "logs",
        records: 1,
        path: "airflow/etl_order_ingestion_dag/manual__2026-12-23T10:00:00Z/task.log",
      },
    ],
  };
  await page.route("**/api/connectors/airflow/incidents", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(mockItem),
    });
  });
  await page.route("**/api/incidents/INC-AF0001", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(mockItem),
    });
  });
  await page.route("**/api/incidents/INC-AF0001/package*", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        incident: mockItem,
        detection: {
          severity: "high",
          failure_domain: "data_pipeline",
          incident_status: "likely",
          first_affected_component: "etl_order_ingestion_dag",
          business_impact: "Delayed order ingestion",
          affected_components: ["etl_order_ingestion_dag"],
          detection_rationale: ["Task failure corroborated by DAG run log."],
          evidence_refs: ["EV-1-001"],
        },
        investigation: {
          timeline: [],
          hypotheses: [
            {
              id: "H1",
              origin: "model",
              description: "Schema validation rejected task payload",
              mechanism: "Contract mismatch triggered HTTP 422",
              rationale: "Task log shows invalid field type",
              status: "supported",
              confidence: 0.82,
              supporting_evidence: ["EV-1-001"],
              contradicting_evidence: [],
              revision_history: ["Round 2: confirmed against task log"],
            },
            {
              id: "H2",
              origin: "playbook",
              description: "Transient API outage",
              status: "abandoned",
              reasoning_summary: "API responded 200 OK on health check.",
              confidence: 0.1,
              supporting_evidence: [],
              contradicting_evidence: ["EV-1-001"],
            },
          ],
          evidence: [
            {
              id: "EV-1-001",
              origin: "airflow",
              path: "airflow/etl_order_ingestion_dag/manual__2026-12-23T10:00:00Z/task.log",
              content_ref:
                "dags/etl_order_ingestion_dag/dagRuns/manual__2026-12-23T10:00:00Z/taskInstances/load_orders/logs/1",
              retrieved_at: "2026-12-23T10:05:01Z",
              timestamp: "2026-12-23T10:02:00Z",
              tool: "get_logs",
              kind: "logs",
              content: "ERROR HTTP 422 missing field order_total",
              flagged: false,
            },
          ],
          dependencies: {
            upstream: ["orders_api"],
            downstream: ["analytics_mart"],
            evidence_refs: [],
          },
        },
        diagnosis: {
          status: "likely",
          outcome: "probable",
          severity: "high",
          domain: "data_pipeline",
          affected_components: ["etl_order_ingestion_dag"],
          root_cause: "Task load_orders failed due to contract mismatch.",
          symptom: "DAG run failed on load_orders",
          causal_chain: [],
          causal_sequence: ["Schema shifted upstream", "load_orders returned 422"],
          confidence: 0.82,
          confidence_basis: "heuristic",
          missing_evidence: [],
          alternative_explanations: ["Temporary upstream bad batch"],
          limitations: ["Single failed execution inspected"],
          evidence_refs: ["EV-1-001"],
        },
        recommendation: {
          action: "Align task schema parser",
          target: { component: "etl_order_ingestion_dag", file: "task.py" },
          reason: "HTTP 422 confirms missing required field.",
          proposed_change: "Propose adding schema version guard before load.",
          risk: "low",
          impact: ["etl_order_ingestion_dag"],
          validation_plan: ["Run staging DAG dry run"],
          rollback_plan: "Revert proposed parser update",
          evidence_refs: ["EV-1-001"],
          status: "proposed_not_applied",
        },
        approval: {
          status: "pending_approval",
          reviewer: "",
          comments: "",
          decided_at: "",
          changes_applied: false,
        },
        audit: {
          run: 1,
          trace: [
            {
              stage: "investigate",
              event: "Model assessed evidence and abandoned H2",
              sequence: 1,
              timestamp: "2026-12-23T10:05:02Z",
              round: 1,
              tool: "get_logs",
              evidence_refs: ["EV-1-001"],
              detail: {
                selected_tools: ["get_logs"],
                supporting: ["EV-1-001"],
                revisions: ["Abandoned H2 after checking task log"],
              },
            },
          ],
        },
        usage: {
          provider: "openai",
          model: "mocked-model",
          returned_model: "mocked-model-v1",
          duration_ms: 420,
          tool_calls: 1,
          rounds: 1,
          rounds_completed: 1,
          model_calls: 2,
          fallback_count: 0,
          input_tokens: 512,
          output_tokens: 128,
          external_services: ["openai-compatible"],
          limits: { rounds: 4, calls: 12 },
          mode: "model_multi_round",
          stop_reason: "sufficient_evidence",
        },
      }),
    });
  });

  await page
    .getByRole("button", { name: "Check connection and load DAGs" })
    .click();
  await expect(
    page.getByText("Reachable · Healthy", { exact: true }),
  ).toBeVisible();
  await dagSelect.selectOption("etl_order_ingestion_dag");
  await expect(
    page.getByLabel("Execution").locator("option"),
  ).toContainText(["manual__2026-12-23T10:00:00Z · failed"]);
  await page
    .getByLabel("Execution")
    .selectOption("manual__2026-12-23T10:00:00Z");
  await page
    .getByLabel("Abnormal signal")
    .fill("Task load_orders failed with HTTP 422");
  await page.getByRole("button", { name: "Inspect sources" }).click();

  await expect(page.getByText("Probable", { exact: true })).toBeVisible();
  await expect(page.getByText("PROPOSED — NOT APPLIED")).toBeVisible();
  await expect(page.getByText("heuristic", { exact: true })).toBeVisible();
  await expect(page.getByText("Abandoned", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: /Evidence \(1\)/ }).click();
  await expect(
    page.locator("summary").getByText(/Airflow · dag:etl_order_ingestion_dag/),
  ).toBeVisible();

  await page.getByRole("link", { name: "Audit", exact: true }).click();
  await expect(page.getByText("mocked-model-v1")).toBeVisible();
  await expect(page.getByText("512 / 128")).toBeVisible();
  await expect(page.getByText("openai-compatible")).toBeVisible();

  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
});
