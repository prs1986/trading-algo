import webbrowser
from breeze_connect import BreezeConnect

def generate_session():
    """
    Generates a session token for the ICICI Breeze API.
    """
    api_key = input("Enter your API key: ")
    api_secret = input("Enter your API secret: ")

    breeze = BreezeConnect(api_key=api_key)
    webbrowser.open(breeze.get_login_url())
    api_session = input("Enter the API session token from the redirect URL: ")

    breeze.generate_session(api_secret=api_secret, session_token=api_session)

    print(f"Your session token is: {breeze.api_session}")
    print("Please set this as the ICICI_API_SESSION environment variable.")

if __name__ == '__main__':
    generate_session()
