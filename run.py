import os
import multiprocessing

from Engine.paths import get_app_data_dir

APP_DATA_DIR = get_app_data_dir()
os.chdir(APP_DATA_DIR)
os.makedirs(os.path.join(APP_DATA_DIR, "temp"), exist_ok=True)


def start_jarvis():
    print("Charlie is ON")

    from main import start

    start()


def start_hotword():
    print("Listening for hotword...")

    from Engine.features import hotword

    hotword()


if __name__ == "__main__":
    multiprocessing.freeze_support()

    gui_process = multiprocessing.Process(
        target=start_jarvis
    )

    hotword_process = multiprocessing.Process(
        target=start_hotword
    )

    gui_process.start()

    hotword_process.start()

    gui_process.join()

    if hotword_process.is_alive():

        hotword_process.terminate()

        hotword_process.join()

    print("System is shutting down...")