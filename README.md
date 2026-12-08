# Fuel Route Optimizer API

A Django REST Framework API that calculates driving routes between US addresses, identifies available fuel stations along the route, recommends cost-aware fuel stops, and estimates total fuel expenditure.

## Project Overview

The Fuel Route Optimizer helps drivers plan long-distance journeys by combining route calculation with fuel-price information.

Users submit a starting address and destination. The API geocodes both addresses, calculates a driving route, searches for fuel stations near the route, and returns fuel-stop recommendations with estimated costs.

## Features

- **Address Geocoding:** Converts US addresses into geographical coordinates using the US Census Geocoder.
- **Route Calculation:** Uses OSRM to calculate driving routes and distances.
- **Fuel Station Database:** Imports fuel station information and prices from a supplied CSV dataset.
- **Fuel Stop Optimization:** Evaluates available fuel prices and recommends fuel purchases along the route.
- **Fuel Cost Calculation:** Calculates purchased gallons and estimated fuel expenditure.
- **GeoJSON Map Data:** Returns route geometry, starting point, destination, and recommended fuel stops.
- **REST API:** Provides a POST endpoint for route optimization.

## Technology Stack

- Python
- Django
- Django REST Framework
- SQLite
- OSRM Routing API
- US Census Geocoder
- Requests
- GeoJSON

## Vehicle Configuration

The optimization service uses the following vehicle specifications:

| Specification | Value |
|---|---:|
| Maximum driving range | 500 miles |
| Fuel efficiency | 10 MPG |
| Tank capacity | 50 gallons |
| Default initial fuel | 50 gallons |

The starting fuel is assumed to have already been purchased and is not included in the calculated fuel expenditure.

## Project Structure

```text
fuel-route-optimizer/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── ...
│
├── routing/
│   ├── management/
│   │   └── commands/
│   ├── services/
│   │   ├── geocoding.py
│   │   ├── route_service.py
│   │   └── fuel_optimizer.py
│   ├── models.py
│   ├── serializers.py
│   ├── urls.py
│   └── views.py
│
├── fuel_data/
│   └── fuel-prices.csv
│
├── manage.py
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Olukoyataiwohammed/fuel-route-optimizer.git
```

### 2. Navigate into the project

```bash
cd fuel-route-optimizer
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

On macOS/Linux:

```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install django djangorestframework requests python-dotenv
```

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Import fuel station data

Place the supplied fuel-price CSV file at:

```text
fuel_data/fuel-prices.csv
```

Then run:

```bash
python manage.py import_fuel_stations fuel_data/fuel-prices.csv
```

### 7. Start the development server

```bash
python manage.py runserver
```

The API will be available at:

```text
http://127.0.0.1:8000/
```

## API Documentation

### Optimize Route

**Endpoint:**

```http
POST /api/optimize/
```

**Local URL:**

```text
http://127.0.0.1:8000/api/optimize/
```

**Content-Type:**

```text
application/json
```

### Request Body

```json
{
    "start_address": "350 5th Ave, New York, NY 10118",
    "end_address": "1000 Main St, Dallas, TX 75202",
    "initial_fuel_gallons": 50
}
```

`initial_fuel_gallons` is optional and defaults to 50 gallons.

### Successful Response

The API returns:

- Starting and destination address details.
- Geographical coordinates.
- Driving route distance and duration.
- Route geometry.
- Recommended fuel stops.
- Fuel prices and gallons purchased.
- Estimated total fuel cost.
- GeoJSON map data.
- Number of fuel stations considered.

The map is returned as a GeoJSON FeatureCollection containing route and location features.

## External Services

| Service | Purpose |
|---|---|
| US Census Geocoder | Address-to-coordinate conversion |
| OSRM | Driving route calculation |

These services are accessed through their public endpoints. Availability and usage limits may vary.

## Important Notes and Limitations

- Fuel station recommendations depend on stations with available geographical coordinates and valid fuel-price records.
- Stations that have not been geocoded cannot currently be considered by the route optimizer.
- Station proximity and route-position calculations use geographical approximations; actual road detours and station accessibility may differ.
- Fuel prices reflect the supplied dataset and may not represent current market prices.
- The returned GeoJSON can be displayed by a compatible mapping application.
- The public OSRM demonstration service is intended for development and assessment use, not guaranteed production availability.

## Author

**Taiwo Olukoya Hammed**

Python / Django Backend Developer

GitHub: [Olukoyataiwohammed](https://github.com/Olukoyataiwohammed)

Portfolio: [Koya Portfolio](https://koya-portfolio.vercel.app/)

---

Developed as part of a Backend Engineering Assessment.
