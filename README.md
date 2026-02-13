# ICICI Breeze Historical Data Portal

This project provides a web-based frontend for downloading historical data from the ICICI Breeze API.

## Features

- Download historical data for equities, options, and futures.
- Select a date range for the data.
- For equities, download data for a single stock or a universe of stocks (NIFTY 50).
- For options, specify the underlying, and select ATM, OTM, and ITM strikes.
- For futures, specify the underlying and the expiry month.
- View the progress of the download in real-time.
- Receive a confirmation before overwriting an existing database.

## Installation

1.  Clone this repository.
2.  Install the required dependencies:
    ```
    pip install -r requirements.txt
    ```
3.  Create a `cred.yml` file in the root of the project with your API credentials:
    ```yaml
    USER: your_user_id
    PWD: your_password
    TOTP_KEY: your_totp_key
    API_KEY: your_api_key
    API_SECRET: your_api_secret
    ```

## Usage

1.  Run the application:
    ```
    uvicorn main:app --host 0.0.0.0 --port 8000
    ```
2.  Open your web browser and navigate to `http://localhost:8000`.
