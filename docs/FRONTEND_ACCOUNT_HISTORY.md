# Server changes for the app — 20 Oct 2026

Live API: `http://152.53.209.29`  
Prefix: `/api/v1`  
Migration on the server: `0007_account_history`  
Git (local, not pushed): `bce7486`, `3a98f7d`

This note is only the backend work from the client’s stage-1 review. Icons, GutDaily name, Bristol pictures, the bowel-form defaults, Today card alignment, calendar marker size, the calendar debug sentence, and the Apple button on Android are not in this change.

## 1. One account for one confirmed email

`POST /api/v1/auth/google` and `POST /api/v1/auth/apple`.

If Firebase says the email is verified and that email already has a user (including an email-code sign-up), the API returns **that same user**. `user.id` does not change, so the diary stays on the account. Email-code and Google must not open two empty accounts.

The email is compared after trim and lower case.

If that email already exists but Firebase says it is not verified, the API returns **401** with the text `Verify this email in Firebase before linking the account`. Do not start a second local profile in that case.

After a reinstall, pull the diary before showing Today or Explore:

`POST /api/v1/diary/sync`

```json
{ "since": null, "entries": [] }
```

`since: null` (or omitting `since`) now returns **all** of that user’s diary days, oldest first, up to 500. It used to return only the last 31 days, so a reinstall looked empty even when the calendar API still had bowel movements.

Send `since` only for the next incremental sync, using `server_time` from the previous response. If the signed-in `user.id` changed, clear the local cursor and call sync again with `since: null`.

## 2. The 30-day period starts on the first real entry

`user.tracking_started_on` is on `GET /api/v1/auth/me` and on the auth response.  
The same date is `tracking_started_on` on `GET /api/v1/diary`.

| Value | Meaning |
| --- | --- |
| `null` | No diary day has been saved yet. Onboarding does **not** start the clock. |
| `YYYY-MM-DD` | Date of the first saved day. That date is Day 1. |

Any saved day starts it: bowel movement, explicit no bowel movement, food, drink, or factors. A later edit does not move the date later. If an older day is saved afterwards, the date moves earlier to that day.

While `tracking_started_on` is `null`, do not show `Day 1 of 30`. Show:

`Your 30-day journey starts with your first entry`

Days before that date are not missed.

Existing accounts were recalculated on the server: the date is the earliest diary day, or `null` when the account has no days.

## 3. Calendar status — one history for Today, Calendar, and Explore

`GET /api/v1/diary?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`

`day_status`:

| Value | Use it as |
| --- | --- |
| `before_start` | Before the first entry, or the journey has not started. Not missed. Do not draw the missed color. |
| `future` | After today. |
| `open` | Today, the journey has started, nothing saved yet. |
| `missed` | A past day on or after `tracking_started_on` with no diary row. |
| `tracked` | A diary row exists, including food-only or factors-only days. |

`stool_status`:

| Value | Use it as |
| --- | --- |
| `logged` | At least one bowel movement. |
| `none` | The day is marked no bowel movement. |
| `unknown` | No stool answer. This includes `before_start` and a food-only day. |

Do not count a `before_start` day as missed, and do not count it in Explore’s Missed total. Today’s “days tracked” must use the same days the calendar marks `tracked`, not only bowel movements stored on the phone.

## 4. Onboarding is three questions

`GET /api/v1/onboarding/questions` now returns three active questions, in this order:

1. Goal — `single` — “What would you like to understand better?”
2. Concerns — `multi` — “Any specific concerns?”
3. Interests — `tiles` — “What would you like to track?”

The old fourth question, “Let’s start your 30-day journey”, is inactive and is not returned. It is not question 4. Progress on these three screens is `1/3`, `2/3`, `3/3`.

The screen **Build your 30-day gut picture** with the button **Create my account** stays a separate final screen in the app. It is not an API question.

Interests has a new choice:

| Field | Value |
| --- | --- |
| `label` | `Not sure yet` |
| `clears_others` | `true` |

Selecting it clears the other interest tiles. It is not the same action as Skip. Concerns already had `I'm not sure yet` with `clears_others: true`; that one did not change.
