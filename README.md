# Parking Timeline · Stationnement à la minute

[English](https://coolcode.ca/parkingtimeline/) · [Français](https://coolcode.ca/parkingtimeline/fr/)

Compare posted schedules on a single sign pole in Le Plateau-Mont-Royal. This is a dated, incomplete Montréal inventory. Check the curb, all posted signs, adjacent poles and temporary notices in person. This planner cannot confirm permission to park, the limits of a zone or space availability.

<!-- coolcode:guide -->
Try Two arrows at pole 58613 near Rue Prince-Arthur Ouest. In the Wednesday example, a seasonal restriction starts at 08:00 and the permit window starts at 09:00. Switch to the right of the pole to see why the arrow matters.
<!-- /coolcode:guide -->

## Reading a stay

Search for a pole number, a nearby street or a sign code. Compare the panel numbers, wording and arrows with the street. Set the arrival time and length of the stay, then select the side as you face the signs. An example uses illustrative dates. Selecting another pole from the initial example sets the arrival to now.

The timeline clips each recognized window to the stay in Montréal local time. Arrival counts, departure is excluded, and the April 1 to December 1 season includes both dates. Visits through clock changes and ambiguous times require manual review. An arrowless panel appears on both sides as a precaution. A checked permit exception applies only to a recognized S3R row. The planner does not determine whether the permit covers that space or time.

An unsupported code, unclear arrow, all panels pointing away or a temporary notice blocks a calendar reminder. Orange snow-loading notices, hydrants, meters, corners and additional exceptions need a separate check. See the [city's parking guidance](https://montreal.ca/sujets/stationnement-dans-la-rue) and [snow removal signs](https://montreal.ca/en/topics/signage-snow-removal-operations). There is no snow-removal API connection.

After on-site confirmation, an upcoming restriction within the stay can produce an iCalendar reminder with a requested 15-minute alert. Verify alerts and timing when importing. The file omits the pole, coordinates and permit choice.

## Source and coverage

The initial December 21, 2026 sign edition includes 12,754 panels on 7,721 poles. It times 11,076 panels from 184 reviewed no-parking, no-stopping or permit codes. The other 1,678 panels remain visible for manual review. Even a fully timed stack may omit a rule on the street. Counts on the page come from the selected file. Editions are reviewed manually.

Adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) from Ville de Montréal [Signalisation (stationnement sur rue)](https://donnees.montreal.ca/dataset/stationnement-sur-rue-signalisation-courant) and [Géobase](https://donnees.montreal.ca/dataset/geobase). Each saved JSON includes the two publisher file dates, source URLs and SHA-256 digests of the raw files. The publisher URLs serve the latest available files.

- The extractor keeps Plateau records marked Réel, excludes off-street flags and removal actions, and groups panels by pole in descending POSITION_POP order.
- The diagram uses Géobase road centre lines and public pole coordinates. The nearest line within 35 m supplies a possible street label. A second name within 130 m helps with orientation. Labels are approximate, especially at corners. Missing labels stay unassigned.
- Arrow hints use [J.-S. Bourdeau, Polytechnique Montréal, 2014, table 3-3](https://publications.polymtl.ca/1529/1/2014_JeanSimonBourdeau.pdf#page=56). The historical mapping is 0 none, 2 left, 3 right, 8 both. Verify these against the signs.
- In a saved edition, each pole stores its number, longitude and latitude in millionths of degrees, two name indices (−1 for absent), then its panels. Each panel stores the sign code, arrow code and city panel ID. The codes table retains original descriptions even when there is no reviewed schedule.

## Privacy and connections

The visitor can enter hours directly or crop one sign at a time from a photo. On request the browser loads a locally hosted English Tesseract model. It may misread French, symbols or digits. Correct the text, choose a suggested code, then confirm a pole and inspect its signs. A photo never sets arrows or changes the timeline. [Reader credits and licences](web/cc-lens/NOTICE.txt).

Search terms, edited times, permit selections, photo and recognized text stay in the tab. Copying a link includes the public pole number and edition. Opening the map sends the displayed coordinates to OpenStreetMap. Street Namesakes receives a public street name and borough. Dock Diary opens the Montréal BIXI network. Links to Meter Math and Parking Ledger cover other cities. CoolCode's common visit counter and navigation run on the published pages.

## Expand or customize

Edit `web/settings.json`. For example, append this preset under `examples` using a public pole ID present in the latest edition.

```json
{"pole": 6220, "time": "2027-05-05T07:15", "stay": 75, "side": "right", "en": "Wednesday morning", "fr": "Mercredi matin"}
```

Use a distinct pole ID for each preset. Visitors can search the entire edition. Set `maximumStayMinutes` between 1 and 1440, and `reminderMinutes` between 1 and 120. Review presets and quick buttons when lowering the maximum duration.

For a refresh use Python 3.12 or later and a fresh temporary directory.

```sh
review=$(mktemp -d)
python3 scripts/capture.py "$review" --download --propose
diff -u scripts/checked.json "$review/proposed.json"
```

1. Compare new wording and schedules with the city CSV and current guidance. Edit `scripts/checked.json` only after reviewing each change. Do not automatically approve proposed rules. Hours are minute pairs after midnight, weekdays use ISO numbers and `season` selects April 1 through December 1. Unlisted codes remain manual. Changed descriptions on approved codes stop extraction.
2. Run `python3 scripts/capture.py "$review"`. Check the printed date, source licence, counts, some known locations, coverage warnings and arrow assumptions. If accepted, copy the printed dated JSON into `web/editions/` under the same name. Prepend its date to `editions` in settings. Preserve old editions and avoid overwriting an existing date.
3. Check each preset against the new edition and update affected examples, test fixtures and source notes. A dated file embeds its own code definitions. Older editions keep their original coverage.
4. Run the checks below and preview both languages. Commit the reviewed inputs, settings, source and tests together. Leave `dist/` and raw downloads out. Successful builds on `main` deploy through GitHub Pages. Verify both published routes, public pole links, the selected edition and sitemap, and sync the metadata and marked guide with the CoolCode hub.

## Test and preview

Use Node 24 and Python 3.12 or later. The build runs offline. Playwright is needed only for browser tests.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install --with-deps chromium
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

Open http://localhost:8000/ and http://localhost:8000/fr/. The build adds the common navigation pass after generating all public pages. Both languages have their own canonical URL, language alternates and dataset metadata.
