from __future__ import annotations

import tempfile
import unittest
import urllib.request
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from backend.Engine import (
    assistant,
    chat_history,
    features,
    llm,
    news,
    pc_control,
    privacy,
    voice,
)
from backend.Engine.commands import match_command


class PrivacyModeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app_data = tempfile.TemporaryDirectory()
        self.original_enabled = privacy._enabled
        self.path_patch = patch(
            "backend.Engine.privacy.get_app_data_dir",
            return_value=Path(self.app_data.name),
        )
        self.path_patch.start()
        privacy._enabled = None

    def tearDown(self) -> None:
        privacy._enabled = self.original_enabled
        self.path_patch.stop()
        self.app_data.cleanup()

    def test_identity_commands_toggle_privacy_mode(self) -> None:
        enabled_reply = match_command("hide ur identity!")
        self.assertTrue(privacy.is_enabled())
        self.assertIn("Privacy Mode is on", enabled_reply)
        self.assertEqual(
            (Path(self.app_data.name) / "settings" / "privacy_mode.txt").read_text(
                encoding="utf-8"
            ),
            "on",
        )

        disabled_reply = match_command("show your identity")
        self.assertFalse(privacy.is_enabled())
        self.assertIn("Privacy Mode is off", disabled_reply)

    def test_privacy_mode_blocks_optional_outbound_integrations(self) -> None:
        privacy.set_enabled(True)
        with patch.object(urllib.request, "urlopen") as urlopen:
            with patch.dict(news._cache, {}, clear=True):
                result = news.get_daily_news("world", force=True)
            self.assertIsNone(llm.reply("Tell me a joke"))
            self.assertFalse(chat_history.is_history_enabled())
            urlopen.assert_not_called()

        self.assertFalse(result["success"])
        self.assertIn("Privacy Mode is on", result["error"])
        with self.assertRaisesRegex(RuntimeError, "Privacy Mode is on"):
            chat_history._get_collection()

    def test_enabling_privacy_mode_closes_existing_history_client(self) -> None:
        client = Mock()
        with (
            patch.object(chat_history, "_client", client),
            patch.object(chat_history, "_collection", object()),
        ):
            privacy.set_enabled(True)

        client.close.assert_called_once_with()

    def test_privacy_toggle_command_is_not_saved_to_cloud_history(self) -> None:
        with patch.object(assistant, "_save_chat") as save_chat:
            assistant.handle_text_command("hide ur identity", source="voice")

        self.assertTrue(privacy.is_enabled())
        save_chat.assert_not_called()

    def test_persona_name_and_greeting_follow_privacy_mode(self) -> None:
        privacy.set_enabled(False)
        self.assertIn("I'm Vision", llm.fast_greeting())
        self.assertIn("You are Vision", llm._system_prompt())

        privacy.set_enabled(True)
        self.assertIn("I'm Wanda", llm.fast_greeting())
        self.assertIn("You are Wanda", llm._system_prompt())

    def test_server_voice_selection_follows_persona(self) -> None:
        male = SimpleNamespace(name="Microsoft David", id="david", gender="male")
        female = SimpleNamespace(name="Microsoft Zira", id="zira", gender="female")

        self.assertIs(voice._choose_voice([male, female], "Vision", "David"), male)
        self.assertIs(voice._choose_voice([male, female], "Wanda"), female)

    def test_time_query_works_without_pc_access(self) -> None:
        fixed_time = datetime(2025, 1, 2, 16, 5).astimezone()
        with (
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=False),
            patch("backend.Engine.pc_control.datetime") as mocked_datetime,
        ):
            mocked_datetime.now.return_value = fixed_time
            result = pc_control.handle_pc_command("what time is it?")

        self.assertEqual(result, "The current local time is 04:05 PM.")

    def test_notepad_command_parses_english_and_roman_urdu(self) -> None:
        phrases = {
            "write hello from Vision in Notepad": "hello from Vision",
            "write in Notepad: hello from Vision": "hello from Vision",
            "notepad pe likho hello from Vision": "hello from Vision",
        }
        with (
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=True),
            patch(
                "backend.Engine.pc_control.write_notepad_note",
                return_value={"path": "note.txt"},
            ) as write_note,
        ):
            for phrase, content in phrases.items():
                with self.subTest(phrase=phrase):
                    pc_control.handle_pc_command(phrase)
                    write_note.assert_called_with(content)

    def test_notepad_essay_command_generates_and_saves_requested_topic(self) -> None:
        command = (
            "write an essay on notepad the essay about my favourite book Quran Majeed"
        )
        with (
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=True),
            patch.object(llm, "generate_essay", return_value="Generated essay") as generate,
            patch(
                "backend.Engine.pc_control.write_notepad_note",
                return_value={"path": "essay.txt"},
            ) as write_note,
            patch("backend.Engine.commands.openapps") as open_app,
        ):
            result = match_command(command, speak_result=False)

        generate.assert_called_once_with("my favourite book Quran Majeed")
        write_note.assert_called_once_with("Generated essay")
        open_app.assert_not_called()
        self.assertIn("Wrote your essay and opened it in Notepad", result)

    def test_notepad_essay_command_does_not_generate_in_privacy_mode(self) -> None:
        privacy.set_enabled(True)
        with (
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=True),
            patch.object(llm, "generate_essay") as generate,
            patch("backend.Engine.pc_control.write_notepad_note") as write_note,
        ):
            result = match_command(
                "write an essay about Quran Majeed in Notepad",
                speak_result=False,
            )

        self.assertIn("Privacy Mode is on", result)
        generate.assert_not_called()
        write_note.assert_not_called()

    def test_privacy_mode_allows_local_notepad_note(self) -> None:
        privacy.set_enabled(True)
        with (
            patch(
                "backend.Engine.pc_control.get_app_data_dir",
                return_value=Path(self.app_data.name),
            ),
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=True),
            patch("backend.Engine.pc_control.IS_WINDOWS", True),
            patch("backend.Engine.pc_control.subprocess.Popen") as popen,
        ):
            reply = pc_control.handle_pc_command(
                "write a private local note in Notepad"
            )

        note_files = list((Path(self.app_data.name) / "notes").glob("note-*.txt"))
        self.assertEqual(len(note_files), 1)
        self.assertEqual(
            note_files[0].read_text(encoding="utf-8"),
            "a private local note",
        )
        self.assertIn(str(note_files[0]), reply)
        popen.assert_called_once_with(["notepad.exe", str(note_files[0])])

    def test_shutdown_requires_confirmation(self) -> None:
        settings = {"enabled": True, "confirm_dangerous": True}
        with (
            patch("backend.Engine.pc_control._settings", return_value=settings),
            patch("backend.Engine.pc_control.subprocess.Popen") as popen,
        ):
            request = pc_control.handle_pc_command("shutdown my computer")
            self.assertIn('Say or type "confirm"', request)
            popen.assert_not_called()

            result = pc_control.handle_pc_command("confirm")

        self.assertEqual(result, "Executing shutdown.")
        popen.assert_called_once_with(["shutdown.exe", "/s", "/t", "1"])

    def test_privacy_voice_input_requires_local_recognition(self) -> None:
        privacy.set_enabled(True)
        with patch(
            "backend.Engine.voice.offline_speech_recognition_available",
            return_value=False,
        ):
            result = assistant.handle_voice_command()

        self.assertEqual(result["userMessage"], "")
        self.assertIn("PocketSphinx isn't installed", result["reply"])

    def test_privacy_voice_input_uses_offline_recognition(self) -> None:
        privacy.set_enabled(True)
        recognizer = Mock()
        recognizer.listen.return_value = object()
        recognizer.recognize_sphinx.return_value = "time batao"
        speech_recognition = MagicMock()
        speech_recognition.Recognizer.return_value = recognizer
        speech_recognition.Microphone.return_value.__enter__.return_value = Mock()

        with (
            patch("backend.Engine.voice.sr", speech_recognition),
            patch("backend.Engine.voice.pyaudio", object()),
        ):
            result = voice.talk()

        self.assertEqual(result, "time batao")
        recognizer.recognize_sphinx.assert_called_once()
        recognizer.recognize_google.assert_not_called()

    def test_privacy_mode_blocks_external_browser_and_music_actions(self) -> None:
        privacy.set_enabled(True)
        with (
            patch("backend.Engine.pc_control.webbrowser.open") as open_url,
            patch("backend.Engine.features.webbrowser.open") as open_site,
            patch("backend.Engine.features.speak"),
        ):
            url_result = pc_control.open_target("https://example.com")
            site_result = features.openwebsites("open google")
            music_result = features.playmusic("lofi")

        self.assertIn("Privacy Mode is on", url_result["error"])
        self.assertIn("Privacy Mode is on", site_result)
        self.assertIn("Privacy Mode is on", music_result)
        open_url.assert_not_called()
        open_site.assert_not_called()

    def test_disabled_pc_access_blocks_local_app_launches(self) -> None:
        with (
            patch("backend.Engine.pc_control.pc_access_enabled", return_value=False),
            patch("backend.Engine.commands.openapps") as open_app,
        ):
            result = match_command("open calculator")

        self.assertIn("PC access is disabled", result)
        open_app.assert_not_called()
