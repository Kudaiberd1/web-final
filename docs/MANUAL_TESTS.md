# Manual browser test checklist

Run with demo data (`python seed.py`). Use two browsers or one private window for two users.

| # | Scenario | Expected | Pass |
|---|---|---|---|
| 1 | Register a new account | Redirected to home, "Welcome" toast, name in header | |
| 2 | Log in with a wrong password | "Incorrect email or password", password cleared | |
| 3 | Open `/my.html` while logged out | Redirected to login, then back after login | |
| 4 | Create a meetup with empty fields | Field errors shown, nothing sent | |
| 5 | Create a valid meetup | Detail page, 1/N players, organiser badge | |
| 6 | Reload the page, then restart the backend and reload | Meetup still there (PostgreSQL) | |
| 7 | Edit the meetup and set the limit below current players | 409 message shown | |
| 8 | As another user, open `/edit.html?id=<someone else's>` | "You can only edit meetups you organise" | |
| 9 | As another user, call PUT with the API in `/docs` | 403 | |
| 10 | Join a meetup | Toast, seat turns green, player listed | |
| 11 | Join again with the API | 409 "already joined" | |
| 12 | Fill a meetup, then try to join with a third user | Button shows "Meetup is full"; API returns 409 | |
| 13 | Leave a meetup, then rejoin | Seat freed, then taken again | |
| 14 | Organiser tries to leave (API) | 409 | |
| 15 | Open a past meetup (Uno championship) | "Finished", no Join button; API join returns 409 | |
| 16 | Filters: search, game, location, free seats only, past | List updates, URL updates | |
| 17 | Stop the backend and reload the home page | Error state with "Try again" | |
| 18 | Title `<img src=x onerror=alert(1)>` | Shown as plain text, nothing runs | |
| 19 | Mobile width (390px) and dark mode | Layout fits, readable contrast | |
| 20 | Log out | Token removed, header shows Log in | |
