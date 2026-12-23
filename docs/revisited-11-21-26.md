Can see a few additional paths and features for this project.

# Next Steps
- Implement more data sources
- automated script and crontab entry
    - maybe a dockerized solution
- figure out usb connection detection
    - watch dbus events for kindle connection?
- note: if in container, teh host dbus watcher would trigger a docker exec command to trigger events, OR we could somehow have dynamic usb passthroguh for the container? unsure if odcker is capable.

# Scrapers
- Weather
    - Would prefer not needing an api token
- Music Releases
    - track by querying an api?
    - use spotify api to query for new releases from artists my account follows??
- Today in History
- Quote from personal quote list/database


# Webpage
- Scroll Builder
    - Choose sources
    - add links/tokens
    - rudimentary design capabilities
- Scroll viewer
    - a route for viewing for those not insane
