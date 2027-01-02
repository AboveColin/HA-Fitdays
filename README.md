# Fitdays for Home Assistant

[![hacs][hacs-badge]][hacs]

Home Assistant integration for Fitdays and ICOMON smart scales: the Robi S6 and
the rebadged body-composition scales that use the Fitdays app.

Your scale computes fat, muscle, water, bone mass, BMR and body age from
bio-impedance, uploads them, and then they stay inside the app. This integration
reads them into Home Assistant.

## Why not Bluetooth?

The other smart-scale options in Home Assistant read the scale over BLE. That
costs you three things.

Home Assistant has to be in Bluetooth range at the moment you step on, or the
weigh-in is lost. You get weight and little else, because the body-composition
maths runs in the vendor's cloud rather than on the scale. And you get no
history from before the day you set it up.

This integration reads the Fitdays cloud instead, so a weigh-in lands in Home
Assistant wherever you took it, with every metric and your existing history.

## Features

- One device per person. A Fitdays account can hold several member profiles, and
  each becomes its own Home Assistant device, so a shared scale does not produce
  one ambiguous pile of sensors. A profile added in the app appears without a
  reload.
- Body composition: weight, BMI, body fat in percent and kg, muscle in percent
  and kg, skeletal muscle, body water, bone mass, protein, subcutaneous and
  visceral fat, BMR, body age and impedance.
- Target weight and the distance to it.
- A **Weigh-in** event for every new weigh-in, with the weight and the change since
  the one before it.
- Tape measurements such as waist and hips, for accounts on Fitdays 2.0.
- Diagnostics, system health, and English, Dutch, Simplified Chinese and Traditional Chinese translations.

## Installation

### HACS

1. HACS → Integrations → ⋮ → **Custom repositories**
2. Add `https://github.com/AboveColin/HA-Fitdays`, category **Integration**
3. Install **Fitdays**, then restart Home Assistant

### Manual

Copy `custom_components/fitdays` into your `config/custom_components/` directory and
restart.

## Configuration

**Settings → Devices & Services → Add Integration → Fitdays**

Pick the cloud your account lives on:

- **Fitdays 2.0** if you use version 2 of the Fitdays app.
- **Fitdays+** if the Fitdays app moved your account to Fitdays+.
- **Fitdays** for Fitdays app versions before 2.0.

Then enter the email and password you use in that app, plus the two-letter
country code your account is registered in, `NL` by default.

For **Fitdays** and **Fitdays+**, your password is hashed (double MD5, exactly
as the app does it) before anything leaves Home Assistant, and only the digest
is stored in the config entry, never the plaintext. The digest is what lets the
integration silently renew an expired session without asking you to log in
again.

For **Fitdays 2.0**, nothing derived from the password is stored. The entry
keeps an access token and a refresh token, and renews them itself. See
[Fitdays 2.0](#fitdays-20) for what that means in practice.

## Entities

Per member profile:

| Sensor | Notes |
|---|---|
| Weight | kg, with measurement context as attributes |
| BMI | |
| Body fat | %, with Body fat mass in kg as a second sensor |
| Muscle | %, with Muscle mass in kg as a second sensor |
| Skeletal muscle | % (mass variant disabled by default) |
| Body water | % (mass variant disabled by default) |
| Bone mass | kg |
| Protein | % (mass variant disabled by default) |
| Visceral fat | index |
| Basal metabolic rate | kcal |
| Body age | years |
| Last measurement | timestamp |
| Waist, hip, chest and other circumferences | cm, Fitdays 2.0 only. A sensor appears once you have measured that part. Each keeps its own last value, with `measured_at` as an attribute |
| Subcutaneous fat, Heart rate, Impedance, Target weight, Weight to target, Measurements | disabled by default, enable as needed |

Heart rate only reports on scales that measure it (`measures_heart_rate` on the
device). On a scale without it the sensor stays *unknown*, not *unavailable*.

### An automation on a weigh-in

The **Weigh-in** event entity fires for each new weigh-in. Its attributes are
`weight_kg`, `change_kg`, `bmi`, `body_fat_pct`, `weight_only` and `measured_at`.

```yaml
triggers:
  - trigger: state
    entity_id: event.ada_weigh_in
    not_from: "unavailable"
    not_to: "unavailable"
actions:
  - action: notify.mobile_app_phone
    data:
      message: >-
        {{ trigger.to_state.attributes.weight_kg }} kg
        ({{ trigger.to_state.attributes.change_kg }} kg)
```

Home Assistant reads the cloud every 30 minutes, so the event can be that late. A
weigh-in from the time that Home Assistant was off does not fire.

## History from the cloud

The account keeps every weigh-in, and each refresh downloads 400 days of it.
On every start the integration writes that history into Home Assistant's long
term statistics, one row per hour, under each sensor's own entity id. A
statistics graph card therefore shows the weight trend from before the
integration was installed, not only from the day you set it up.

What that does and does not give you:

- Statistics only, so the numeric sensors (weight, BMI, body fat, and the rest
  that carry a measurement state class) get a past. The counter and the
  timestamp sensors do not.
- Two weigh-ins in the same hour become one row holding their minimum, maximum
  and mean, which is the resolution the recorder stores.
- No state history and no logbook entries for the past. Home Assistant's own
  history view starts when the integration does.
- Importing the same hour again overwrites that row, so a restart rewrites
  rather than duplicates.
- The import is skipped when the recorder is not set up.

### Moved to Fitdays+?

Recent versions of the Fitdays app offer to move your account to Fitdays+.
After the move, the old Fitdays login stops working and Home Assistant asks you
to sign in again. Choose **Fitdays+** in that dialog and use the same email and
password.

Fitdays+ numbers its member profiles differently, so the sensors come back as
new entities. Long-term history from the old entities stays where it is.

### Fitdays 2.0

The Fitdays 2.0 app moves accounts to a new cloud. After that, the old Fitdays
login either fails or keeps working without any weigh-in taken since. In both
cases, add the integration again or reconfigure it with **Fitdays 2.0**, using
the same email and password.

- **One session per account.** Signing in from Home Assistant signs the phone
  app out, and signing in to the phone app again signs Home Assistant out. Home
  Assistant then asks you to re-authenticate. It never signs in by itself, so
  it cannot take the session back from your phone without you.
- The login finds the region (EU, US or China) itself, starting from the
  country code.
- Heart rate is not read from Fitdays 2.0 yet, because the format of that field
  is not known.
- Fitdays 2.0 numbers its member profiles differently, so the sensors come back
  as new entities. Long-term history from the old entities stays where it is.

The protocol comes from measurements in
[issue #11](https://github.com/AboveColin/HA-Fitdays/issues/11). Logins on
China and US accounts were confirmed there. A login on an EU account has not
been confirmed yet; reports are welcome.

## Notes and limitations

- Cloud polling every 30 minutes. A scale gets stepped on a couple of times a
  day, so polling harder buys nothing.
- A weigh-in taken without proper skin contact comes back weight-only, with no
  impedance and so no body composition. The body-composition sensors go to
  unknown for that weigh-in rather than holding their previous value, and the
  `weight_only` attribute on the weight sensor says why.
- The integration is read-only. It never writes to your Fitdays account.
- The 400-day window is the client default. A measurement older than that is
  not downloaded, so it cannot be imported either.
- Brand artwork lives in `custom_components/fitdays/brand/` (icon and logo, at
  1x and 2x). The Fitdays teal square works on light and dark, so there are no
  separate dark-mode variants. Home Assistant reads that folder from 2026.3.0
  onward; on older cores the integration renders without an icon.

## Disclaimer

Not affiliated with or supported by GUANGDONG ICOMON or Fitdays. Built on
[`fitdays`](https://github.com/AboveColin/fitdays), an unofficial client derived
from the app's own traffic. The endpoints can change without notice.

## Supporting the project

This project is free and stays free. If it is useful to you, you can support its
development through [GitHub Sponsors](https://github.com/sponsors/AboveColin).
Sponsorship is voluntary and unlocks nothing: every feature, fix and security
update ships in the public release.

## Licence

MIT, see [LICENSE](LICENSE).

[hacs]: https://github.com/hacs/integration
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg
