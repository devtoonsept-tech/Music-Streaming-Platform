PROJECT SOUND
=============

Run the Flask backend from the Project Sound folder in PowerShell.

    Set-Location Backend
    .\venv\Scripts\python.exe app.py

In a second terminal in the Project Sound folder, start the frontend.

    .\Backend\venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1

Open http://127.0.0.1:5500/login.html. The frontend uses the Flask API on
port 5000. The Supabase connection is configured in Backend/.env.

LISTENING AND REWARDS

- A track counts when at least one second has played. After two tracks,
  the next track starts after an eligible sponsored ad, if one is available.
- Each completed ad earns the listener one coin. The balance appears at the
  top of Discover and includes previous completed ads. If a confirmation
  times out, use Retry coin credit. The same impression counts once.
- The existing Supabase ad playback function handles advertiser billing.
  Listener rewards use its completed impressions and require no new table.

LISTENING LOCATION

- Open the location control on Discover to save a country and optional city.
  Leave the city empty for country-wide ad targeting. State and area are
  available for campaigns with more specific targeting.
- Use device location to look up your city. Your browser needs to allow
  location access. Open the app on localhost or HTTPS for this feature.
  The app keeps your saved location if the device lookup is unavailable.
- In the advertiser dashboard, choose a city or all of India for a campaign.
  A campaign needs to be active and have available advertiser credits.

To confirm Flask can reach Supabase, open http://127.0.0.1:5000/api/health.
