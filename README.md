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

Use `python app.py --port 5081` if port 5080 is busy. If your executable is outside the PATH, start with `BGPREADER=/absolute/path/to/bgpreader python app.py`. The app uses the existing BGPReader executable, so your virtual environment only needs Flask and its dependencies.

## Run and reuse queries

1. Enter one or more IPv4 or IPv6 CIDRs, or expand **Collector, peer, and row settings** and enter a peer ASN. Multiple prefixes are matched within the same query.
2. Select the time window, project, and record type. Fixed dates are UTC. A relative window ends at the time you click **Run query**. **Load example** fills a short historical Route Views RIB query.
3. Select **Run query**. Click a bar to filter the evidence table to that interval, or use the observation type filter. Select **Details** to inspect a peer observation. The result count includes separate observations from different peers and collectors.
4. Use **Save favorite** to name the form settings. Load the favorite, edit its settings, and choose **Update favorite** or **Save as new**. Running a query with unsaved edits does not update the favorite.
5. **Recent runs** shows the latest 100 runs. Opening one loads its original resolved UTC window and displays its stored results. Edit the form and select **Run query** to create a new run.
6. **Copy command** copies the resolved BGPReader arguments. The command can be rerun in a terminal. The app applies its own row and runtime limits outside the CLI. **Export CSV** downloads all observations collected for the selected run, including query settings and run status alongside each row. It is available after the run stops.

## Runtime and local data

- Runs use CAIDA's BGPStream broker and need Internet access to the broker and collector archives. A narrower UTC window and specific collector usually help when using a busy prefix or multiple data sources.
- The app runs one query at a time. It stops after ten minutes or when another matching observation would exceed the selected row limit. Completed, cancelled, limited, timed-out, and interrupted runs retain any committed rows. Read **Query details** for timeout messages or BGPReader diagnostics.
- RIB results are routing table snapshots from selected peers. A withdrawal belongs to a particular peer and collector. A query with zero matching updates does not show whether a prefix was routed in that interval.
- Favorites, run settings, and observations are stored in `data/workbench.sqlite3`. To use a different directory, set `BGP_WORKBENCH_DIR` before starting. Stop the app before moving or backing up the data directory.
- The app listens on localhost and uses Flask's development server for single-user local use.

[BGPReader documentation](https://bgpstream.caida.org/docs/tools/bgpreader)
