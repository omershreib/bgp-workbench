# BGP Workbench

A local Flask interface for running BGPReader investigations against CAIDA's broker and the Route Views and RIPE RIS archives.

## Start on Ubuntu

Install Python's virtual environment support if it is missing.

```bash
sudo apt install python3-venv
```

Open a terminal in the extracted `bgp-workbench` directory. Check that BGPReader is on your PATH, create an environment, and start the app.

```bash
command -v bgpreader
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5080](http://127.0.0.1:5080) in your browser. Keep the terminal open while using the app. Press Ctrl+C to stop it. On later launches, run `source .venv/bin/activate` and `python app.py` from the same directory.

Use `python app.py --port 5081` if port 5080 is busy. If your executable is outside the PATH, start with `BGPREADER=/absolute/path/to/bgpreader python app.py`. The app uses the existing BGPReader executable, so install the Python dependencies listed in requirements.txt.

To upgrade an existing installation, stop the app and extract the new ZIP over the existing `bgp-workbench` directory. Activate your existing virtual environment and rerun `python -m pip install -r requirements.txt` before restarting. The ZIP contains source files. Your virtual environment, favorites, and run history stay in place. If you customized the Flask bind address or trusted host names directly in `app.py`, carry those edits over to the new file.

## Run and reuse queries

1. Enter one or more IPv4 or IPv6 CIDRs, a peer ASN, or a transit path. The last two filters are under **AS path, collectors, peers, and row limit**. Multiple prefixes are matched within the same query.
2. Select the time window, project, and record type. Fixed dates are UTC. A relative window ends at the time you click **Run query**. **Load example** fills a short historical Route Views RIB query.
3. Select **Run query**. Click a bar to filter the evidence table to that interval, or use the observation type filter. Select **Details** to inspect a peer observation. The result count includes separate observations from different peers and collectors.
4. Use **Save favorite** to name the form settings. Load the favorite, edit its settings, and choose **Update favorite** or **Save as new**. Running a query with unsaved edits does not update the favorite.
5. **Recent runs** shows the latest 100 runs. Opening one loads its original resolved UTC window and displays its stored results. Edit the form and select **Run query** to create a new run.
6. **Copy command** copies the resolved BGPReader arguments. The command can be rerun in a terminal. The app applies its own row and runtime limits outside the CLI. **Export CSV** downloads all observations collected for the selected run, including query settings and run status alongside each row. It is available after the run stops.

## Search across prefixes by transit AS path

Use **Transit AS path** to match a transit ASN (for example, `3491`) or a contiguous path sequence in collector-to-origin order (for example, `3491 198949 26337`). Leave **Prefixes** blank to search across all prefixes observed by the selected collectors and peers. If you enter prefixes or peer ASNs, those filters also apply.

BGPReader prefilters with `-A`. The app checks the ordered AS sequence and requires an unambiguous origin other than the first ASN in the filter. This excludes origin-only matches and ASNs that appear only inside an AS set or confederation segment.

Use **Updates** during the event and choose **Export prefixes** when the run finishes. The export has one row per prefix with first and last matching observations and distinct collector/peer pairs. Use **Export CSV** for full AS paths and individual announcements. If a run reaches its row or time limit, repeat it in smaller collector groups and combine the results.

A matching announcement is evidence that one peer advertised the path. To confirm a change, rerun with the candidate prefixes and no path filter. Compare the same peer and collector before, during, and after the event. Use a pre-event RIB with subsequent updates to establish the baseline if there was no pre-event announcement. AS-path filters omit withdrawals and replacement paths that no longer match. An AS path does not locate the routers that forwarded the traffic.

## Runtime and local data

- Runs use CAIDA's BGPStream broker and need Internet access to the broker and collector archives. A narrower UTC window and specific collector usually help when using a busy prefix or multiple data sources.
- The app runs one query at a time. It stops after ten minutes or when another matching observation would exceed the selected row limit. Completed, cancelled, limited, timed-out, and interrupted runs retain any committed rows. Read **Query details** for timeout messages or BGPReader diagnostics.
- RIB results are routing table snapshots from selected peers. A withdrawal belongs to a particular peer and collector. A query with zero matching updates does not show whether a prefix was routed in that interval.
- Favorites, run settings, and observations are stored in `data/workbench.sqlite3`. To use a different directory, set `BGP_WORKBENCH_DIR` before starting. Stop the app before moving or backing up the data directory.
- The app listens on localhost and uses Flask's development server for single-user local use.

[BGPReader documentation](https://bgpstream.caida.org/docs/tools/bgpreader)

## Live stream

Select **Live stream** under **Time window**, set the session duration (1–120 minutes), choose any RIS collector names under advanced settings, and select **Start stream**. Workbench connects directly to RIPE RIS Live and refreshes results while it is running. It ends at the scheduled duration or row limit. **Stop stream** ends the session early and keeps the collected observations for export. You can save a live configuration as a favorite. Running it again opens a new stream. Recent runs retain the collected results from each session. Live sessions capture updates arriving from the feed. Select an archive query to view RIBs or replay a past interval.

## Raspberry Pi collector limit

On detected Raspberry Pi hardware, Workbench defaults to **4 named collectors maximum** and launches BGPReader with `LIBTRACEIO=buffers=2` unless your launch environment already sets `LIBTRACEIO`. The collector limit is enforced by the backend for both archive and live runs, including loaded favorites. Enter collector names explicitly. If your Pi still runs out of memory, restart with a lower limit, such as:

```bash
BGP_MAX_COLLECTORS=2 python app.py
```

Keep your usual launch arguments. If you launch via systemd, set `Environment=BGP_MAX_COLLECTORS=2` under `[Service]` in the unit override and restart the service. On other hosts the cap is off by default. Setting it to `0` disables it. The cap limits collectors per run. Actual RAM usage also depends on the selected archive files and other processes on the machine.

## Evidence filters and counts

The five cards summarize the whole run. **Unique prefixes** counts distinct observed CIDRs. **Unique origin ASNs** counts distinct single numeric origin ASNs. Missing origins and AS sets are excluded. Clicking a column header sorts the full result before paginating. Prefix sorting uses IP network order and origin sorting is numeric. Use the evidence filters for exact CIDRs, origin ASNs, collector names, and an inclusive UTC time range. The end filter includes sub-second timestamps within the selected second. CSV exports include the entire run.

## Communities

The Communities column previews the raw values and a decoded remark when available. **Details** lists every tag BGPReader supplied, its meaning where documented, and the source. The full observation CSV includes the raw tags and decoded remarks.

The built-in catalog includes selected well-known communities and a sample of Arelion's published tags. Operator-specific meanings differ by network and can change over time. A known tag describes an intended action or an informational label. Confirming which policy actually selected or exported a route requires additional routing evidence. Unknown tags retain their original values. Coverage is limited to the attributes supplied by the archive reader or live feed.

To add verified definitions, create `communities.json` in the directory that holds `workbench.sqlite3` and restart. Use exact values as keys. Each entry needs a category, remark, and source URL. Built-in entries take precedence.

```json
{
  "64512:100": {
    "category": "Informational",
    "remark": "Example private-AS tag documenting an internal route classification.",
    "source": "https://example.org/routing-policy"
  }
}
```

[RIS Live protocol](https://ris-live.ripe.net/manual/) · [IANA well-known communities](https://www.iana.org/assignments/bgp-well-known-communities/) · [Arelion community reference](https://www.arelion.com/our-network/bgp-routing/bgp-communities)
