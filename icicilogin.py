'''
:Special Thanks to the person who gave me access to his trading account to prepare the code
:description: Code to automate login in icici breeze
:author: Tapan Hazarika
:license: MIT
'''
__author__ = "____Tapan Hazarika____"

import os
import rsa
import yaml
import json
import pyotp
import httpx
import logging
import asyncio
import binascii
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import quote
from pathlib import Path

#logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
#logging.basicConfig(level=logging.DEBUG)

class BreezeLogin:
    BASE =  "https://api.icicidirect.com/apiuser"
    API_BASE =  "https://api.icicidirect.com/breezeapi/api/v1"
    ROUTES = {
        "login" : f"{BASE}/login?api_key=",
        "trade" : f"{BASE}/tradelogin",
        "getotp" : f"{BASE}/tradelogin/getotp",
        "validate" : f"{BASE}/tradelogin/validateuser",
        "customerdetails" : f"{API_BASE}/customerdetails",
    }
    HEADERS = {
            "Content-Type": "application/json",
        }

    def __init__(self):
        with open('cred.yml') as f:
            cred = yaml.load(f, Loader=yaml.FullLoader)

        self.user = cred["USER"]
        self.password = cred["PWD"]
        self.totp = cred["TOTP_KEY"]
        self.apikey = cred["API_KEY"]
        self.apisecret = cred["API_SECRET"]
        # Store session file under user's home in a hidden folder
        base_dir = Path.home() / ".breeze_icici"
        base_dir.mkdir(parents=True, exist_ok=True)
        self.session_config = str(base_dir / 'login_config.json')
        self.current_date = datetime.now().strftime("%d-%m-%Y")

    def encode(self, key, value):
        exponent, modulus = key.split("~")

        publickey = rsa.PublicKey(int(modulus, 16), int(exponent, 16))
        encrypted_key = rsa.encrypt(message = value.encode('utf-8'), pub_key=publickey)
        encrypted_hex = binascii.hexlify(encrypted_key).decode('utf-8')
        return encrypted_hex

    async def fetch_api_session(self):

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                                    url = f'{self.ROUTES["login"]}{quote(self.apikey)}'
                                )
                response.raise_for_status()
                logging.debug("SessionLogin : {}".format(response.text))

                if response.status_code == 200:
                    res_cookies = response.cookies
                    cookies = {
                        "AlteonAPI" : res_cookies.get("AlteonAPI"),
                        "nginx_srv_id" : res_cookies.get("nginx_srv_id")
                        }

                    soup = BeautifulSoup(response.content, 'html.parser')
                    form = soup.find('form', {'name': 'frmLog'})

                    if form:
                        app_key = form.find('input', {'name': 'AppKey'})['value']
                        time_stamp = form.find('input', {'name': 'time_stamp'})['value']
                        checksum = form.find('input', {'name': 'checksum'})['value']

                    logging.info('AppKey: {}'.format(app_key))
                    logging.info('time_stamp: {}'.format(time_stamp))
                    logging.info('checksum: {}'.format(checksum))

                    response = await client.post(
                                      url = self.ROUTES["trade"],
                                      cookies = cookies,
                                      data = {
                                        "AppKey": app_key,
                                        "time_stamp": time_stamp,
                                        "checksum": checksum,
                                      }
                                    )
                    response.raise_for_status()
                    logging.debug("Tradelogin : {}".format(response.text))

                    if response.status_code == 200:
                        cookies.update(
                            {
                                "ASP.NET_SessionId" : response.cookies.get("ASP.NET_SessionId")
                            }
                        )

                        soup = BeautifulSoup(response.content, 'html.parser')
                        login_form = soup.find('div', class_='form-group pb-2 text-center')

                        if login_form:
                            btnsubmit = login_form.find('input', {'id': 'btnSubmit'})['value']
                            hidplk = login_form.find('input', {'id': 'hidplk'})['value']
                            hidenc = login_form.find('input', {'id': 'hidenc'})['value']
                            hidslk = login_form.find('input', {'id': 'hidslk'})['value']
                            hidredurl = login_form.find('input', {'id': 'hidredurl'})['value']

                        logging.info("btnsubmit: {}".format(btnsubmit) )
                        logging.info("hidplk: {}".format(hidplk))
                        logging.info("hidenc: {}".format(hidenc))
                        logging.info("hidslk: {}".format(hidslk))
                        logging.info("hidredurl: {}".format(hidredurl))

                        hidp = self.encode(key = hidenc, value = self.password)

                        logging.info("hidp : {}".format(hidp))

                        data = {
                            "txtuid" : self.user,
                            "txtPass" : "************",
                            "hidp" : hidp,
                            "chkssTnc" : "Y",
                            "btnSubmit" : btnsubmit,
                            "hidenc" : hidenc,
                            "hidplk" : hidplk,
                            "hidredurl" : hidredurl,
                            "hidslk" : hidslk,
                            "hidPATH" : "",
                            "hidPARAM" : "",
                            "hidpaths" : "",
                            "hidparams" : "",
                            "hiddob" : ""
                        }

                        response = await client.post(
                                            url = self.ROUTES["getotp"],
                                            cookies = cookies,
                                            data = data
                                        )
                        response.raise_for_status()
                        logging.debug("Getotp : {}".format(response.text))

                        if response.status_code == 200:
                            soup = BeautifulSoup(response.content, 'html.parser')

                            button1 = soup.find('input', {'id': 'Button1'})['value']
                            hitk = soup.find('input', {'id': 'hitk'})['value']
                            udid = soup.find('input', {'id': 'udid'})['value']
                            hidsd = soup.find('input', {'id': 'hidsd'})['value']
                            hiistotp = soup.find('input', {'id': 'hiistotp'})['value']
                            hiforotp = soup.find('input', {'id': 'hiforotp'})['value']

                            logging.info("Button1: {}".format(button1))
                            logging.info("hitk: {}".format(hitk))
                            logging.info("udid: {}".format(udid))
                            logging.info("hidsd: {}".format(hidsd))
                            logging.info("hiistotp: {}".format(hiistotp))
                            logging.info("hiforotp: {}".format(hiforotp))

                            otp_data = {
                                    "hiotp" : "",
                                    "Button1" : button1,
                                    "hitk" : hitk,
                                    "udid" : udid,
                                    "hidsd" : hidsd,
                                    "hiistotp" : hiistotp,
                                    "hiforotp" : hiforotp
                                }

                            data.update(otp_data)

                            response = await client.post(
                                            url = self.ROUTES["validate"],
                                            cookies = cookies,
                                            data = {
                                                **data,
                                                "hiotp": pyotp.TOTP(self.totp).now()
                                                }
                                            )
                            response.raise_for_status()
                            logging.debug("Validate : {}".format(response.text))

                            if response.status_code == 200:
                                soup = BeautifulSoup(response.content, 'html.parser')

                                api_session = soup.find('input', {'id': 'API_Session'})['value']

                                logging.info("API_Session: {}".format(api_session))

                                return api_session
        except(httpx.RequestError, Exception) as e:
            logging.debug("Api Session Error : {}".format(e))

    async def fetch_session_token(self):

        try:
            api_session = await self.fetch_api_session()
            body = {
                "SessionToken": api_session,
                "AppKey": self.apikey,
            }
            body = json.dumps(body, separators=(',', ':'))

            async with httpx.AsyncClient() as client:
                response = await client.request(
                                method = "GET",
                                url = self.ROUTES["customerdetails"],
                                data = body,
                                headers = self.HEADERS
                            )
            response.raise_for_status()
            logging.debug("Customer_Details : {}".format(response.text))
            if response:
                session_token = response.json().get("Success", {}).get("session_token", '')
                logging.info("Session Token : {}".format(session_token))
                return session_token
        except(httpx.RequestError, Exception) as e:
            logging.debug("Session Token Error : {}".format(e))

    def manage_session_data(self, data=None, operation="w"):
        # Ensure parent directory exists
        Path(self.session_config).parent.mkdir(parents=True, exist_ok=True)
        with open(self.session_config, operation) as json_file:
            if operation == "w":
                json.dump(
                    data,
                    json_file,
                    indent= 4
                )
            else:
                login_data = json.load(json_file)
                return login_data

    def get_api_session(self):
        session_token = asyncio.run(self.fetch_api_session())
        return session_token

    def get_session_token(self):
        session_token = asyncio.run(self.fetch_session_token())
        return session_token

    def get_session_data(self):
        self.token = self.get_api_session()
        data = {
            "date" : self.current_date,
            "api_secret" : self.apisecret,
            "token" : self.token,
        }
        return data

    def check_session_token(self, hard_refresh= False):
        if hard_refresh:
            session_data = self.get_session_data()
            self.manage_session_data(data = session_data)
            return self.apisecret, self.token

        if os.path.exists(self.session_config):
            session_data = self.manage_session_data(operation= "r")
            if session_data["date"] == self.current_date:
                return session_data["api_secret"], session_data["token"]
            else:
                session_data = self.get_session_data()
                self.manage_session_data(data = session_data)
                return self.apisecret, self.token
        else:
            session_data = self.get_session_data()
            self.manage_session_data(data = session_data)
            return self.apisecret, self.token

if __name__ == "__main__":
    bz = BreezeLogin()

    # If need only api_session key then only run

    #api_session = bz.get_api_session()
    #print(api_session)

    # If need session_token without saving to json file to use in own code (not official breezeconnect)

    #session_token = bz.get_session_token()
    #print(f"SESSION_TOKEN : {session_token}")

    # If need session_token to use in breezeconnect generate_session then run below function.
    # It will load session token from saved file if the token is saved within same date
    # or fetch it from breeze api . if token is not working (expired) within same day
    # because of logged out or any other reason use this with hard_refresh = True

    api_secret, session_token = bz.check_session_token(hard_refresh= False)
    print(f"API_SECRET : {api_secret} , SESSION_TOKEN : {session_token}")
    import json



    # Create a dictionary with the credentials
    credentials = {
        'API_SECRET': api_secret,
        'SESSION_TOKEN': session_token
    }

    # Specify the file path
    file_path = 'cred.json'

    # Save the credentials to a JSON file
    with open(file_path, 'w') as json_file:
        json.dump(credentials, json_file)

    # Print a confirmation message
    print(f"Credentials saved to {file_path}")

    #   Previously, I made some mistake by thinking session token we needed for  generate_session
    #   function of breezeconnect is same what we get as session_token. but it needs api_session token
    #   so I corrected it. now it will save the correct session token to use with breezeconnect api.
