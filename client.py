import requests

BASE_URL = "http://127.0.0.1:8000"


def create_conversation():

    try:
        response = requests.post(
            f"{BASE_URL}/conversations",
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            return result["thread_id"]

        else:
            result = response.json()
            print(result["error"]) 
            return None

    except requests.exceptions.Timeout:
        print("Request timed out.")

    except requests.exceptions.ConnectionError:
        print("Unable to connect to the backend.")

    except requests.exceptions.JSONDecodeError:
        print("Invalid JSON response from backend.")

    except requests.exceptions.RequestException:
        print("An error occurred while sending the request.")

    return None


def send_message(thread_id, user_query):

    try:
        response = requests.post(
            f"{BASE_URL}/chat",
            json={
                "thread_id": thread_id,
                "query": user_query
            },
            timeout=120
        )

        if response.status_code == 200:

            result = response.json()

            print(result["response"])

            if result.get("memory_saved") is False:
                print("Warning: Conversation could not be saved.")

        else:
            result = response.json()
            print(result["error"])    

    except requests.exceptions.Timeout:
        print("Request timed out.")

    except requests.exceptions.ConnectionError:
        print("Unable to connect to the backend.")

    except requests.exceptions.JSONDecodeError:
        print("Invalid JSON response from backend.")

    except requests.exceptions.RequestException:
        print("An error occurred while sending the request.")


def main():

    thread_id = create_conversation()

    if thread_id is None:
        return

    print("Conversation ID:", thread_id)

    while True:

        user_query = input("\nEnter: ").strip()

        if user_query.lower() in ["stop", "end"]:
            break

        if user_query.lower() == "new":

            new_thread_id = create_conversation()

            if new_thread_id is not None:
                thread_id = new_thread_id
                print("New conversation ID:", thread_id)

            continue

        if not user_query:
            print("Please enter a query.")
            continue

        send_message(thread_id, user_query)


if __name__ == "__main__":
    main()