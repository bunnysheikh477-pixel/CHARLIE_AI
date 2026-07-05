import random
# import playont
import pyautogui
import pywhatkit
import eel
import pygame.mixer as sound
import pvporcupine
from  .config import ASSISTANT_NAME
import pyaudio
import os
import webbrowser
from Engine.voice import speak
import sqlite3
import time
import struct
sound.init()
conn=sqlite3.connect("charlie.db")
cursor=conn.cursor()

CONTACTS_FILE = os.path.join(os.path.dirname(__file__), "contacts.txt")


# def ensure_contacts_file():
#     if not os.path.exists(CONTACTS_FILE):
#         with open(CONTACTS_FILE, "w", encoding="utf-8") as f:
#             f.write("# Contact list for assistant call feature\n")
#             f.write("# Add one contact per line in this format:\n")
#             f.write("# Name,Phone\n")
#             f.write("# Use international phone format without + or dashes.\n")
#             f.write("# Example:\n")
#             f.write("# John Doe,15551234567\n")
#             f.write("# Alice Smith,447911123456\n\n")


# def load_contacts_from_file():
#     ensure_contacts_file()
#     contacts = []
#     try:
#         with open(CONTACTS_FILE, encoding="utf-8") as f:
#             for line in f:
#                 line = line.strip()
#                 if not line or line.startswith("#"):
#                     continue
#                 parts = [part.strip() for part in line.split(",", 1)]
#                 if len(parts) != 2:
#                     continue
#                 name, phone = parts
#                 if name and phone:
#                     contacts.append((name, phone))
#     except Exception:
#         pass
#     return contacts


# def findcontact(name):
#     query = name.lower().strip()
#     contacts = load_contacts_from_file()
#     exact_matches = [c for c in contacts if c[0].lower() == query]
#     if exact_matches:
#         return exact_matches[0]

#     partial_matches = [c for c in contacts if query in c[0].lower()]
#     if partial_matches:
#         return partial_matches[0]

#     return None


# def extractcontact_name(query):
#     text = query.lower().strip()
#     name = text

#     if "call to " in text:
#         name = text.split("call to ", 1)[1]
#     elif text.startswith("call "):
#         name = text[5:]
#     elif " call " in text:
#         name = text.split(" call ", 1)[1]

#     for prefix in ["please ", "could you ", "can you ", "would you "]:
#         if name.startswith(prefix):
#             name = name[len(prefix):]
#             break

#     return name.strip()


def openwebsites(query):
    sites = {
        "youtube": "youtube.com",
        "google": "google.com",
        "facebook": "facebook.com",
        "instagram": "instagram.com",
        "whatsapp": "web.whatsapp.com",
        "github": "github.com",
        "chatgpt":"chatgpt.com",
        "canva":"canva.com",
        "twitter":"twitter.com",
        "linkedin":"linkedin.com",
        "gemini":"gemini.com",
        "claude":"claude.ai",
        "netlify":"netlify.com",
        "replit":"replit.com",
        "railway":"railway.app",
        "rills":"rills.io"
        
    }

    for key, url in sites.items():
        if key in query:
            webbrowser.open(url)
            return

    speak("Website not found")


def openapps(query):
    apps = {
        "notepad": "notepad",
        "calculator": "calc",
        "cmd": "cmd",
        "paint": "mspaint"
    }

    for key, app in apps.items():
        if key in query:
            os.system(app)
            return

    speak("App not found")

# import webbrowser





def extractcontact_name(query):
    """
    Extract contact name from commands like:
    'call Ali'
    """
    query = query.lower().replace("call", "").strip()
    return query


def find_contact(contact_name):
    """
    Search for a contact in the database.
    """
    try:
        cursor.execute(
            "SELECT name, phone FROM contacts WHERE name LIKE ?",
            (f"%{contact_name}%",)
        )

        result = cursor.fetchone()

        if result:
            return result  # (name, phone)

        return None

    except Exception as e:
        print("Database error:", e)
        return None


def call_contact(contact_name):
    """
    Call a specific contact.
    """
    contact = find_contact(contact_name)

    if not contact:
        speak(f"{contact_name} not found.")
        return

    name, phone = contact

    # Clean phone number
    phone = str(phone).replace(" ", "").replace("-", "")

    try:
        speak(f"Calling {name}")
        pywhatkit.call(phone)

    except Exception as e:
        speak(f"Unable to call {name}")
        print(e)


def call_random_contact():
    """
    Call a random person from the contacts database.
    """
    try:
        cursor.execute("SELECT name, phone FROM contacts")
        contacts = cursor.fetchall()

        if len(contacts) == 0:
            speak("No contacts found.")
            return

        name, phone = random.choice(contacts)

        phone = str(phone).replace(" ", "").replace("-", "")

        speak(f"Calling {name}")

        pywhatkit.call(phone)

    except Exception as e:
        speak("Error while making the call.")
        print(e)


def performingtasks(query):
    if "call to random person" in query or "call random person" in query:
        call_random_contact()
    else:
        contact_name = extractcontact_name(query)
        call_contact(contact_name)



def systemcommands(query):
    if "shutdown" in query:
        os.system("shutdown /s /t 1")

    elif "restart" in query:
        os.system("shutdown /r /t 1")

    elif "sleep" in query:
        os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        


def hotword():
    porcupine=None
    paud=None
    audio_stream=None
    try:
       
        # pre trained keywords    
        porcupine=pvporcupine.create(keywords=["charlie","alexa"]) 
        paud=pyaudio.PyAudio()
        audio_stream=paud.open(rate=porcupine.sample_rate,channels=1,format=pyaudio.paInt16,input=True,frames_per_buffer=porcupine.frame_length)
        
        # loop for streaming
        pause_flag = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'temp', 'hotword_pause')
        while True:
            # If pause flag exists, release audio resources and wait until cleared
            if os.path.exists(pause_flag):
                print("Hotword paused (waiting for listening to finish)")
                try:
                    if audio_stream is not None:
                        audio_stream.close()
                        audio_stream = None
                except Exception:
                    pass
                try:
                    if paud is not None:
                        paud.terminate()
                        paud = None
                except Exception:
                    pass

                # wait until the flag file is removed
                while os.path.exists(pause_flag):
                    time.sleep(0.3)

                # re-open audio resources after resume
                if paud is None:
                    paud = pyaudio.PyAudio()
                if audio_stream is None:
                    audio_stream = paud.open(rate=porcupine.sample_rate,channels=1,format=pyaudio.paInt16,input=True,frames_per_buffer=porcupine.frame_length)

            keyword=audio_stream.read(porcupine.frame_length)
            keyword=struct.unpack_from("h"*porcupine.frame_length,keyword)

            # processing keyword comes from mic 
            keyword_index=porcupine.process(keyword)

            # checking first keyword detetcted for not
            if keyword_index>=0:
                print("hotword detected")

                # pressing shorcut key win+j
                import pyautogui as autogui
                autogui.keyDown("win")
                autogui.press("j")
                time.sleep(2)
                autogui.keyUp("win")
                
    except:
        if porcupine is not None:
            porcupine.delete()
        if audio_stream is not None:
            audio_stream.close()
        if paud is not None:
            paud.terminate()


def playmusic(query):
    try:
        pywhatkit.playonyt(query)
        speak(f"Playing {query} on YouTube")
    except Exception as e:
        speak(f"Error playing music: {str(e)}")
            
@eel.expose
def playassistantsound():
    music1= 'www\\Assets\\start_sound.mp3'
    sound.music.load(music1)
    sound.music.play()
            