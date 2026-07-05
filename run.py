import multiprocessing

from Engine.features import hotword


def start_jarvis():
    print("Charlie is ON")

    from main import start

    start()


def start_hotword():
    print("Listening for hotword...")

    hotword()


if __name__ == "__main__":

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