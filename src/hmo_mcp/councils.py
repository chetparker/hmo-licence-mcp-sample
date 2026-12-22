"""Council names and the short names ("slugs") the API uses for them.

The API returns a council's full name but asks for its slug, so an agent could not
get from one to the other without this list. Copied from the HMO Licence API's own
list of councils on 21 December 2026. A council missing from here still works if
its slug is given.
"""

import re

COUNCILS = {
    "barnet": "London Borough of Barnet",
    "bath": "Bath & North East Somerset Council",
    "bedfordshire": "Bedford Borough Council",
    "bexley": "London Borough of Bexley",
    "blaby": "Blaby District Council",
    "bridgend": "Bridgend County Borough Council",
    "brighton": "Brighton & Hove City Council",
    "bromsgrove": "Bromsgrove District Council",
    "buckinghamshire": "Buckinghamshire Council",
    "calderdale": "Calderdale Metropolitan Borough Council",
    "cambridge": "Cambridge City Council",
    "cambridgeshire": "Cambridgeshire District Councils",
    "camden": "London Borough of Camden",
    "canterbury": "Canterbury City Council",
    "cardiff": "Cardiff Council",
    "charnwood": "Charnwood Borough Council",
    "chorley": "Chorley Council",
    "croydon": "London Borough of Croydon",
    "east-hampshire": "East Hampshire District Council",
    "eastleigh": "Eastleigh Borough Council",
    "edinburgh": "City of Edinburgh Council",
    "epping-forest": "Epping Forest District Council",
    "epsom-ewell": "Epsom and Ewell Borough Council",
    "fife": "Fife Council",
    "flintshire": "Flintshire County Council",
    "glasgow": "Glasgow City Council",
    "gloucester": "Gloucester City Council",
    "harlow": "Harlow Council",
    "hertsmere": "Hertsmere Borough Council",
    "hounslow": "London Borough of Hounslow",
    "lambeth": "London Borough of Lambeth",
    "leeds": "Leeds City Council",
    "leicester": "Leicester City Council",
    "lewisham": "London Borough of Lewisham",
    "luton": "Luton Borough Council",
    "mansfield": "Mansfield District Council",
    "medway": "Medway Council",
    "newham": "London Borough of Newham",
    "newport": "Newport City Council",
    "north-lincolnshire": "North Lincolnshire Council",
    "norwich": "Norwich City Council",
    "nottingham": "Nottingham City Council",
    "oxford": "Oxford City Council",
    "peterborough": "Peterborough City Council",
    "portsmouth": "Portsmouth City Council",
    "salford": "Salford City Council",
    "sandwell": "Sandwell Metropolitan Borough Council",
    "sevenoaks": "Sevenoaks District Council",
    "sheffield": "Sheffield City Council",
    "south-norfolk": "South Norfolk and Broadland Council",
    "southwark": "London Borough of Southwark",
    "spelthorne": "Spelthorne Borough Council",
    "surrey-heath": "Surrey Heath Borough Council",
    "swindon": "Swindon Borough Council",
    "tamworth": "Tamworth Borough Council",
    "tewkesbury": "Tewkesbury Borough Council",
    "thurrock": "Thurrock Council",
    "tower-hamlets": "Tower Hamlets London Borough Council",
    "vale-of-glamorgan": "Vale of Glamorgan Council",
    "warrington": "Warrington Borough Council",
    "warwick": "Warwick District Council",
    "west-suffolk": "West Suffolk Council",
    "winchester": "Winchester City Council",
    "woking": "Woking Borough Council",
    "wokingham": "Wokingham Borough Council",
}

_FILLER = re.compile(
    r"\b(london borough of|city of|county borough|metropolitan borough|london borough|council|borough|district|city|county)\b"
)


def _simplify(name: str) -> str:
    """'London Borough of Barnet' and 'barnet' both become 'barnet'."""
    words = _FILLER.sub(" ", name.lower().replace("&", " and "))
    return "-".join(re.findall(r"[a-z0-9]+", words))


_BY_NAME = {_simplify(name): slug for slug, name in COUNCILS.items()}


def slug_for(council: str) -> str:
    """Return the API's slug for a council name or slug. Unknown names are passed on in slug form."""
    typed = council.strip().lower()
    if typed in COUNCILS:
        return typed
    simple = _simplify(council)
    return _BY_NAME.get(simple) or simple or typed
