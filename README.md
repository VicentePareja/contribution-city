# Contribution City

Your GitHub contributions as an isometric 3D city. Every day is a building, as tall as that day's work; quiet days are houses, days off are parks, and stretches of days off become lakes and canals. Your record day rises as Santiago's **Gran Torre Costanera**.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="examples/city-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="examples/city-light.svg">
    <img src="examples/city-light.svg" alt="A 3D city drawn from 100 days of GitHub contributions, with the Gran Torre Costanera as the record day">
  </picture>
</p>

**Or in meters:** with `meters: true`, one contribution is one meter. A 300-contribution day is the Gran Torre Costanera, 330 is the Eiffel Tower, and 10 is a moai.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="examples/meters-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="examples/meters-light.svg">
    <img src="examples/meters-light.svg" alt="Six months in meters, as a town: a neighbourhood for each month from July to December, with streets between the weeks, parks and ponds on the quiet days, and real landmarks up to Taipei 101 on the busy ones">
  </picture>
</p>

- **A town of months:** with `layout: months`, each month is a neighbourhood laid out like a page of a wall calendar: a street of seven lots for each week, Sunday to Saturday, and the month's name with its total on a square at its entrance. Avenues run between the months. Time goes left to right and away from you, so this month's towers stand at the back and hide nothing. Today has a crane, and the rest of the month is bare earth, marked out and waiting. The town is a model on a table: a block of land with its soil showing at the sides and a belt of trees around it, dark streets with their markings, houses with white walls, a garden and a fence, parks with ponds on the empty days, cars and street lamps. The days a week shares with another month are open lawn, with a football pitch where it fits, and trees and bushes run along the avenues. Each square has a market, a café and something in its middle, from a fountain to the Christmas tree in December.
- **It moves:** in a town of months, buses, taxis and cars drive round every neighbourhood, people walk, boats sail and there is a match on the pitches. It is plain CSS inside the SVG, so GitHub plays it. Everything moves on one clock, five frames a second, to be light on whoever visits you; it rests after two minutes, and stays still for those who ask their system for less motion. `months` says how many (6 by default, up to 12).
- **A city with light:** in meters, every landmark casts its shadow and the far ones fade a little into the air. With `layout: folded` or `skyline`, the figures go in a row on top so the city gets the whole card, each day stands on its own lot with streets between them, and the rest of the week is marked out, waiting. At night the street lamps come on, and there are stars.
- **All green:** with `mono: true`, every landmark is drawn in the calendar's greens, as light or dark as its real colours.
- **Folded:** with `layout: folded`, the calendar wraps into bands of weeks, with a street between them and the months along each band, so it fills the card.
- **Skyline:** with `layout: skyline`, the days go on a square plot with the tallest at the back and the quiet ones in front, so every building shows. The default, `calendar`, lays them out like GitHub's calendar.
- **Light and dark:** by day the city is plain; at night the windows light up. GitHub shows the one that matches each visitor's theme.
- **Stable:** each building's shape comes from its date, so the city keeps its look and only grows.
- **Private work counts:** the numbers include private contributions if your profile shows them. No repository name is ever read.
- **No dependencies:** four Python files with the standard library. The fonts (Bricolage Grotesque and Inter) are embedded, so the image looks the same everywhere.

## Use it on your profile

1. Create a classic personal access token **with no scopes** at [github.com/settings/tokens/new](https://github.com/settings/tokens/new). It can only read public data, and the contribution calendar is public.
2. Save it as a secret named `CITY_TOKEN` in your profile repository (the one named like your user).
3. Add `.github/workflows/city.yml`:

```yaml
name: Contribution City
on:
  schedule: [{cron: "0 9 * * *"}]  # once a day
  workflow_dispatch:
permissions:
  contents: write
jobs:
  city:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: VicentePareja/contribution-city@v1
        with:
          token: ${{ secrets.CITY_TOKEN }}
          timezone: America/Santiago  # optional: whose "today" it is
      - run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add city-light.svg city-dark.svg
          git diff --cached --quiet || { git commit -m "Contribution City"; git push; }
```

4. Show it in your `README.md`:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="city-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="city-light.svg">
  <img src="city-light.svg" alt="My GitHub contributions as a city">
</picture>
```

To count private contributions, turn on *Include private contributions on my profile* in your profile settings.

| Input | Default | |
|---|---|---|
| `token` | (required) | Reads your contribution calendar |
| `user` | the repository owner | GitHub login to draw |
| `days` | `100` | How many days |
| `out` | `.` | Folder for the two images |
| `meters` | `false` | `true` draws real landmarks, one meter per contribution |
| `layout` | `calendar` | `calendar`, `folded`, `skyline` or `months` |
| `months` | `6` | With `layout: months`, how many whole months (1 to 12) |
| `mono` | `false` | `true` draws every landmark in the calendar's greens |
| `timezone` | `UTC` | Decides what "today" is |

## The landmarks

Each day is the landmark closest in height to its contributions. On small days, which are many, the date picks among the ones that are about as close. Heights are to the tip, from each one's article in the English Wikipedia. Each one is drawn after photos of the real thing. The picture lifts the small ones a little (height to the power of 0.8, or 0.7 in a town of months), or a moai next to the Burj Khalifa would be a dot.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/landmarks-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="examples/landmarks-light.svg">
  <img src="examples/landmarks-light.svg" alt="The landmarks, from a 10-meter moai to the 828-meter Burj Khalifa">
</picture>

## Run it locally

```bash
GITHUB_TOKEN=<token> python3 city.py --user <login> --timezone America/Santiago
python3 city.py --data tests/sample.json --out /tmp/city   # no network: from a file of [date, count] pairs
python3 -m unittest discover tests
```

## Credits

Code under the [MIT License](LICENSE). Fonts: [Inter](https://github.com/rsms/inter) and [Bricolage Grotesque](https://github.com/ateliertriay/bricolage), SIL Open Font License 1.1 ([fonts/](fonts/)). The tower is drawn after photos of the Gran Torre Costanera on Wikimedia Commons.
