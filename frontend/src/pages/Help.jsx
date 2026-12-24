// How data extraction works — a developer-facing explainer of the pipeline
// in ukg_extract_pipeline_dashboard.py: the endpoints it calls, the dates
// each response carries, and how one response feeds the next request.
// The diagrams are inline SVG in the Techne Path tokens so the labels stay
// crisp and match the app without any image assets.

function Method({ children }) {
  return <span className={`ep-method m-${children.toLowerCase()}`}>{children}</span>;
}

function Endpoint({ method, path }) {
  return (
    <p className="ep">
      <Method>{method}</Method>
      <code>{path}</code>
    </p>
  );
}

function Stage({ kicker, title, children }) {
  return (
    <section className="stage">
      <p className="stage-kicker">{kicker}</p>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function WindowFigure() {
  return (
    <figure>
      <svg viewBox="0 0 960 300" role="img" aria-label="The extraction window drawn over the full pay-period calendar; only pay dates inside it are kept">
        <rect x="260" y="130" width="470" height="92" rx="8" fill="#D97D2E" opacity="0.10" stroke="#D97D2E" strokeWidth="1.5" />
        <text x="495" y="118" textAnchor="middle" fontSize="13" fontWeight="600" letterSpacing="1.8" fill="#D97D2E">EXTRACTION WINDOW</text>
        <rect x="60" y="170" width="840" height="12" rx="6" fill="#1B2A41" />
        {[110, 190, 790, 870].map((cx) => (
          <circle key={cx} cx={cx} cy="176" r="6" fill="#FAF7F2" stroke="#55677A" strokeWidth="2" />
        ))}
        {[300, 380, 460, 540, 620, 690].map((cx) => (
          <circle key={cx} cx={cx} cy="176" r="7" fill="#D97D2E" />
        ))}
        <text x="480" y="214" textAnchor="middle" fontSize="14" fill="#55677A">pay-period calendar — returned whole, filtered in code</text>
        <text x="260" y="244" textAnchor="middle" fontSize="14" fontWeight="600" fill="#1B2A41">start date</text>
        <text x="730" y="244" textAnchor="middle" fontSize="14" fontWeight="600" fill="#1B2A41">stop date</text>
        <defs>
          <marker id="arrowBlue" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0,0 L8,4 L0,8 z" fill="#3D6A94" />
          </marker>
        </defs>
        <line x1="712" y1="128" x2="762" y2="86" stroke="#3D6A94" strokeWidth="2.5" markerEnd="url(#arrowBlue)" />
        <rect x="742" y="34" width="192" height="46" rx="8" fill="#fff" stroke="#1B2A41" strokeWidth="1.5" />
        <text x="838" y="62" textAnchor="middle" fontSize="14" fontWeight="600" fill="#1B2A41">in-range pay dates</text>
      </svg>
    </figure>
  );
}

function RelayFigure() {
  const Box = ({ x, n, title, tags }) => (
    <g>
      <rect x={x} y="90" width="220" height="124" rx="10" fill="#1B2A41" />
      <circle cx={x + 22} cy="116" r="5" fill="#D97D2E" />
      <text x={x + 36} y="121" fontSize="16" fontWeight="600" fill="#fff">{n} · {title}</text>
      {tags.map((t, i) => (
        <g key={t}>
          <rect x={x + 22} y={140 + i * 30} width={t.length * 8.4 + 20} height="22" rx="11" fill="#fff" opacity="0.14" />
          <text x={x + 32} y={155 + i * 30} fontSize="13" fill="#fff">{t}</text>
        </g>
      ))}
    </g>
  );
  return (
    <figure>
      <svg viewBox="0 0 960 300" role="img" aria-label="A relay: the calendar response feeds window requests, whose responses feed per-employee requests, whose results consolidate to one CSV per table">
        <defs>
          <marker id="arrowRelay" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">
            <path d="M0,0 L9,4.5 L0,9 z" fill="#3D6A94" />
          </marker>
          <marker id="arrowPatina" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">
            <path d="M0,0 L9,4.5 L0,9 z" fill="#3D7A5E" />
          </marker>
        </defs>
        <Box x="30" n="1" title="Pay calendar" tags={["payGroup", "payDate"]} />
        <Box x="370" n="2" title="Window requests" tags={["per pay group", "per pay date"]} />
        <Box x="710" n="3" title="Per employee" tags={["employeeId"]} />
        <line x1="252" y1="140" x2="364" y2="140" stroke="#3D6A94" strokeWidth="3" markerEnd="url(#arrowRelay)" />
        <text x="310" y="166" textAnchor="middle" fontSize="12.5" fontWeight="600" fill="#3D6A94">cached payGroup</text>
        <text x="310" y="182" textAnchor="middle" fontSize="12.5" fontWeight="600" fill="#3D6A94">+ payDate</text>
        <line x1="592" y1="140" x2="704" y2="140" stroke="#3D6A94" strokeWidth="3" markerEnd="url(#arrowRelay)" />
        <text x="648" y="166" textAnchor="middle" fontSize="12.5" fontWeight="600" fill="#3D6A94">cached employeeId</text>
        <line x1="820" y1="218" x2="820" y2="250" stroke="#3D7A5E" strokeWidth="3" markerEnd="url(#arrowPatina)" />
        <rect x="710" y="256" width="220" height="40" rx="8" fill="#3D7A5E" />
        <text x="820" y="281" textAnchor="middle" fontSize="14" fontWeight="600" fill="#fff">one CSV per table</text>
      </svg>
    </figure>
  );
}

export default function Help() {
  return (
    <div className="help">
      <h1>How data extraction works</h1>
      <p className="lead">
        This page explains what happens when the console extracts data from
        UKG: which API endpoints run, in what order, the dates each response
        carries, and how one response becomes the input to the next request.
        It is written for developers reading the pipeline for the first time;
        the source of truth is <code>ukg_extract_pipeline_dashboard.py</code>.
      </p>

      <Stage kicker="The run window" title="Start and Stop dates bound everything">
        <p>
          Every extraction runs with a <strong>Start</strong> and{" "}
          <strong>Stop</strong> date. Stop defaults to today (UTC) and Start to
          30 days before that; both can be set per run. They travel to UKG as
          timestamps like <code>2026-12-01T00:00:00.000Z</code>.
        </p>
        <p>
          One counter-intuitive fact before any endpoint details: the first
          request is <em>not</em> &ldquo;give me pay periods between Start and
          Stop&rdquo;. The calendar endpoint returns the whole calendar no
          matter what the window is — the window is applied in code, right
          after the response arrives.
        </p>
        <WindowFigure />
      </Stage>

      <Stage kicker="Stage 1" title="Pull the pay-period calendar — whole">
        <Endpoint method="GET" path="payroll/v1/paygroup-payperiods" />
        <p>
          One paged request sequence, 1000 rows per page (<code>per_Page</code>).
          The pipeline follows the <code>Link</code> response header until the
          last page, exactly the way a browser follows &ldquo;next&rdquo;
          links. Each returned row carries a <code>payGroup</code> and a{" "}
          <code>payDate</code> — the date employees were actually paid — plus
          fields like the pay frequency.
        </p>
        <p>
          From this single response the pipeline builds two lists that the rest
          of the run reads:
        </p>
        <ul>
          <li>
            <strong>in-range pay dates</strong> — every <code>payDate</code>{" "}
            that falls inside the Start/Stop window; and
          </li>
          <li>
            <strong>every pay group seen</strong> — kept whole, even groups
            with no in-window pay date (Stage 2 explains why).
          </li>
        </ul>
      </Stage>

      <Stage kicker="Stage 2" title="Pay statements — one POST per pay group">
        <Endpoint method="POST" path="payroll/v1/companies/pay-statements" />
        <p>
          The request body carries the window and the group:{" "}
          <code>{"{ startDate, endDate, payGroup, page: 1, per_Page: 1000, pagesCount: 1 }"}</code>.
          This endpoint paginates differently from Stage 1: the page number
          lives <em>in the JSON body</em>, so the paginator re-POSTs with{" "}
          <code>page</code> incremented until a page comes back short.
        </p>
        <p>
          There is one request per cached pay group — even a group whose pay
          dates all fall outside the window gets one, because{" "}
          <code>startDate</code>/<code>endDate</code> bound the result anyway.
          The window does the filtering; the group list just says which
          companies to ask.
        </p>
      </Stage>

      <Stage kicker="Stage 3" title="Register and deductions — one GET per pay date">
        <Endpoint method="GET" path="payroll/v1/pay-register?payDate=…&per_Page=1000" />
        <Endpoint method="GET" path="payroll/v1/payroll-deductions-history?payDate=…&per_Page=1000" />
        <p>
          Here the in-range pay dates from Stage 1 become request parameters:
          one GET per date, several dates in flight at once. Each response only
          covers the pay runs that actually happened on that date.
        </p>
        <p>
          The pay-register response carries an <code>employeeId</code> on every
          row. The pipeline collects the distinct values — that set is the
          entire input to Stage 4.
        </p>
      </Stage>

      <Stage kicker="Stage 4" title="Employee details — one GET per employeeId">
        <p>
          For every distinct <code>employeeId</code> cached in Stage 3, the
          pipeline calls four detail endpoints:
        </p>
        <table>
          <thead>
            <tr>
              <th>Endpoint</th>
              <th>id parameter</th>
              <th>Returns, among others</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>personnel/v1/employee-employment-details</code></td>
              <td><code>employeeID</code></td>
              <td>
                status, <code>original_hire_date</code>,{" "}
                <code>last_hire_date</code>, <code>date_in_job</code>,{" "}
                <code>termination_date</code>, pay group
              </td>
            </tr>
            <tr>
              <td><code>personnel/v1/employee-job-history-details</code></td>
              <td><code>employeeId</code></td>
              <td>job rows with effective dates</td>
            </tr>
            <tr>
              <td><code>personnel/v1/compensation-details</code></td>
              <td><code>employeeId</code></td>
              <td>rate and salary snapshot</td>
            </tr>
            <tr>
              <td><code>personnel/v1/person-details</code></td>
              <td><code>employeeId</code></td>
              <td>name and personal details</td>
            </tr>
          </tbody>
        </table>
        <p className="note">
          Look closely at the parameter casing: employment details takes{" "}
          <code>employeeID</code> (capital D) while the other three take{" "}
          <code>employeeId</code>. That inconsistency is UKG&rsquo;s, not ours
          — the code preserves it on purpose, because the wrong casing returns
          nothing.
        </p>
        <p className="note">
          If the window contains no pay dates at all, no{" "}
          <code>employeeId</code>s were cached and these stages write empty
          output. That is the correct result, not a failure: nobody was paid in
          the window, so nobody has details to fetch.
        </p>
      </Stage>

      <Stage kicker="The relay" title="How a response becomes the next request">
        <p>
          The pipeline is a relay: each leg&rsquo;s response hands the next leg
          its parameters. The handoffs live in an in-memory cache that exists
          for the duration of one run and is gone when the run ends.
        </p>
        <RelayFigure />
        <table>
          <thead>
            <tr>
              <th>A response carries</th>
              <th>Cached as</th>
              <th>Consumed by</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>payGroup</code> (calendar)</td>
              <td>pay groups</td>
              <td>statements POST body (Stage 2)</td>
            </tr>
            <tr>
              <td><code>payDate</code>, in window</td>
              <td>pay dates</td>
              <td>register + deductions query (Stage 3), reconciliation coverage</td>
            </tr>
            <tr>
              <td><code>employeeId</code> (register rows)</td>
              <td>employee ids</td>
              <td>four detail GETs (Stage 4)</td>
            </tr>
          </tbody>
        </table>
      </Stage>

      <Stage kicker="After the run" title="Pages become tables, tables become checks">
        <p>
          Every paged response lands on disk as <code>.jsonl</code> page files
          under <code>data_extracts/ukg_extracts/&lt;table&gt;/</code>, then a
          consolidation step merges them into one <code>&lt;table&gt;.csv</code>{" "}
          per table — the files you browse on a tenant&rsquo;s Files page.
        </p>
        <p>
          Data Reconciliation — the card on each tenant&rsquo;s page — reads
          those CSVs. The pay dates the calendar produced define each pay
          group&rsquo;s covered window — that is how an employee absent from
          pay statements gets classified as an expected recent hire rather than
          a gap: their start date is later than every covered pay date of their
          group.
        </p>
        <p className="note">
          Every HTTP call is logged as{" "}
          <code>METHOD path -&gt; status (ms)</code> in the run output. When a
          stage looks wrong, that trace is the first place to look.
        </p>
      </Stage>
    </div>
  );
}
