INDIAN_CITY_NAMES = {
    "new delhi": "Delhi",
    "delhi": "Delhi",
    "nct of delhi": "Delhi",
    "national capital territory of delhi": "Delhi",
    "noida": "Noida",
    "new okhla industrial development authority": "Noida",
    "greater noida": "Greater Noida",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "calcutta": "Kolkata",
    "kolkata": "Kolkata",
    "madras": "Chennai",
    "chennai": "Chennai",
}


def normalize_country(value):
    country = " ".join(value.split())
    return "India" if country.casefold() in {"in", "ind", "india"} else country


def normalize_city(value, country):
    if not value:
        return None

    city = " ".join(value.split())
    if country == "India":
        city = INDIAN_CITY_NAMES.get(city.casefold(), city)
    return city or None
