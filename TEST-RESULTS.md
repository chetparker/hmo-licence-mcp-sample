# Test results: live run

4 of 4 tools passed against https://hmo.payapi.market, 21 December 2026, 19:30 UTC.

Written by `scripts/live_check.py`. Real answers. The API key is never written here. Addresses, licence
numbers, names and licence conditions are replaced with "[removed]", and the postcode searched with
"[the postcode searched]".

| Tool | Result | Time |
|---|---|---|
| `check_hmo_service_status` | PASS | 1.08s |
| `list_hmo_licences_in_postcode` | PASS | 0.87s |
| `check_hmo_licence` | PASS | 0.58s |
| `get_hmo_licence_details` | PASS | 0.61s |

## check_hmo_service_status

Sent:

```json
{}
```

Got back:

```json
{
  "status": "ok",
  "version": "1.0.0",
  "redis_connected": true
}
```

## list_hmo_licences_in_postcode

Sent:

```json
{
  "postcode": "[the postcode searched]"
}
```

Got back:

```json
{
  "postcode": "[the postcode searched]",
  "council": "Oxford City Council",
  "count": 21,
  "results": [
    {
      "address": "[removed]",
      "licence_number": "[removed]",
      "licence_type": "HMO",
      "licence_status": "expired",
      "expiry_date": "2018-11-19",
      "max_occupancy": 4,
      "max_households": 4,
      "note": "This licence has expired. It ended on 19 November 2018. It may have been renewed since: this is the council's register as it was when last copied. Ask the council to be certain."
    },
    {
      "address": "[removed]",
      "licence_number": "[removed]",
      "licence_type": "HMO",
      "licence_status": "expired",
      "expiry_date": "2018-11-11",
      "max_occupancy": 4,
      "max_households": 4,
      "note": "This licence has expired. It ended on 11 November 2018. It may have been renewed since: this is the council's register as it was when last copied. Ask the council to be certain."
    },
    "(19 more, left out here)"
  ],
  "last_updated": "2026-05-06T06:29:18.175358+00:00",
  "data_source": "https://www.oxford.gov.uk/info/20197/private_rented_accommodation/1116/houses_in_multiple_occupation_hmos",
  "data_copied_on": "2026-05-06",
  "data_note": "This is the council's register as copied on 6 May 2026. It may have changed since.",
  "council_slug": "oxford"
}
```

## check_hmo_licence

Sent:

```json
{
  "postcode": "[the postcode searched]",
  "house": "[removed]"
}
```

Got back:

```json
{
  "licensed": false,
  "licence_status": "expired",
  "address_matched": "[removed]",
  "council": "Oxford City Council",
  "licence_number": "[removed]",
  "licence_type": "HMO",
  "expiry_date": "2018-11-19",
  "max_occupancy": 4,
  "max_households": 4,
  "last_updated": "2026-05-06T06:29:18.175358+00:00",
  "data_source": "https://www.oxford.gov.uk/info/20197/private_rented_accommodation/1116/houses_in_multiple_occupation_hmos",
  "data_copied_on": "2026-05-06",
  "data_note": "This is the council's register as copied on 6 May 2026. It may have changed since.",
  "reason": "licence_expired",
  "council_slug": "oxford",
  "note": "This licence has expired. It ended on 19 November 2018. It may have been renewed since: this is the council's register as it was when last copied. Ask the council to be certain. House numbers are matched loosely, so '12' can match 'Flat 1, 12'. Check address_matched is the property you meant."
}
```

## get_hmo_licence_details

Sent:

```json
{
  "licence_number": "[removed]",
  "council": "Oxford City Council"
}
```

Got back:

```json
{
  "address": "[removed]",
  "licence_number": "[removed]",
  "licence_type": "HMO",
  "licence_status": "expired",
  "expiry_date": "2018-11-19",
  "max_occupancy": 4,
  "max_households": 4,
  "council": "Oxford City Council",
  "licensee_name": "[removed]",
  "start_date": "2017-11-20",
  "conditions": null,
  "last_updated": "2026-05-06T06:29:18.175358+00:00",
  "data_source": "https://www.oxford.gov.uk/info/20197/private_rented_accommodation/1116/houses_in_multiple_occupation_hmos",
  "data_copied_on": "2026-05-06",
  "data_note": "This is the council's register as copied on 6 May 2026. It may have changed since.",
  "council_slug": "oxford",
  "note": "This licence has expired. It ended on 19 November 2018. It may have been renewed since: this is the council's register as it was when last copied. Ask the council to be certain."
}
```
