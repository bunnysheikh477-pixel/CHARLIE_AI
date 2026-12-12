
$(document).ready(function () {

    if (window.eel && typeof eel.init === "function") {
        eel.init();
    } else {
        console.error("Eel bridge is unavailable.");
    }

    if ($.fn.textillate) {
        $(".text").textillate({
            loop: true,
            sync: true,
            in: {
                effect: "bounceIn"
            },
            out: {
                effect: "bounceOut"
            }

        });
    } else {
        console.warn("Textillate animation is unavailable.");
    }

    // Dynamic SiriWave: init low, pulse, and boost on mic activity
    var siriWaveInstance = null;
    var isCommandRunning = false;
    var siriBase = { width: 800, height: 200, style: 'ios9' };

    function createSiriWave(amplitude, speed) {
        const container = document.getElementById('siri-container');
        const SiriWaveConstructor = window.SiriWave &&
            (typeof window.SiriWave === "function"
                ? window.SiriWave
                : window.SiriWave.default);
        if (!container || typeof SiriWaveConstructor !== "function") {
            return null;
        }

        if (siriWaveInstance) {
            siriWaveInstance.setAmplitude(amplitude);
            siriWaveInstance.setSpeed(speed);
            return siriWaveInstance;
        }

        // small gradient background for depth
        container.style.background = 'radial-gradient(circle at 30% 20%, rgba(0,170,255,0.12), transparent 35%), radial-gradient(circle at 80% 80%, rgba(0,85,255,0.1), transparent 30%)';
        container.style.borderRadius = '8px';

        try {
            siriWaveInstance = new SiriWaveConstructor({
                container: container,
                width: siriBase.width,
                height: siriBase.height,
                style: siriBase.style,
                color: "#00AAFF",
                amplitude: amplitude,
                speed: speed,
                autostart: true
            });
        } catch (error) {
            console.error("SiriWave visualization could not start:", error);
            return null;
        }

        return siriWaveInstance;
    }

    // gentle default wave
    createSiriWave(0.45, 0.18);

    if ($.fn.textillate) {
        $(".siri-message").textillate({
            loop: true,
            sync: true,
            in: {
                effect: "fadeInUp",
                sync: true
            },
            out: {
                effect: "fadeOutUp",
                sync: true
            }

        });
    }

    function playAssistantSound() {
        if (!window.eel || typeof eel.playassistantsound !== "function") {
            console.error("Eel sound bridge is unavailable.");
            return;
        }

        eel.playassistantsound()().catch(console.error);
    }

    $("#MicBtn").click(function () {
        if (isCommandRunning) {
            return;
        }

        playAssistantSound();
        $("#Oval").prop("hidden", true);
        $("#SiriWave").prop("hidden", false);
        // boost visualization for active listening
        try { createSiriWave(1.1, 0.5); } catch (e) { }
        runCommand();
    });

    function doc_keyUp(e) {
        // this would test for whichever key is 40 (down arrow) and the ctrl key at the same time

        if (e.key === 'j' && e.metaKey) {
            if (isCommandRunning) {
                return;
            }

            playAssistantSound();
            $("#Oval").prop("hidden", true);
            $("#SiriWave").prop("hidden", false);

            try { createSiriWave(1.1, 0.5); } catch (e) { }
            runCommand();
        }

    }
    document.addEventListener('keyup', doc_keyUp, false);

    function runCommand(message) {
        if (isCommandRunning) {
            return;
        }
        isCommandRunning = true;

        Promise.resolve()
            .then(function () {
                if (!window.eel || typeof eel.allcommands !== "function") {
                    throw new Error("Eel command bridge is unavailable.");
                }
                return eel.allcommands(message)();
            })
            .catch(function (error) {
                console.error("Command request failed:", error);
            })
            .finally(function () {
                $("#SiriWave").prop("hidden", true);
                try { createSiriWave(0.45, 0.18); } catch (e) { }
                $("#Oval").prop("hidden", false);
                isCommandRunning = false;
            });
    }

    // to play assisatnt 
    function PlayAssistant(message) {

        if (message.trim() !== "" && !isCommandRunning) {

            $("#Oval").prop("hidden", true);
            $("#SiriWave").prop("hidden", false);
            try { createSiriWave(0.9, 0.35); } catch (e) { }
            runCommand(message);
            $("#chatbox").val("");
            $("#MicBtn").prop("hidden", false);
            $("#SendBtn").prop("hidden", true);

        }

    }

    // toogle fucntion to hide and display mic and send button 
    function ShowHideButton(message) {
        if (message.length == 0) {
            $("#MicBtn").prop('hidden', false);
            $("#SendBtn").prop('hidden', true);
        }
        else {
            $("#MicBtn").prop('hidden', true);
            $("#SendBtn").prop('hidden', false);
        }
    }

    // key up/input event handler on text box
    $("#chatbox").on("keyup input", function () {

        let message = $("#chatbox").val();
        ShowHideButton(message)

    });

    // send button event handler
    $("#SendBtn").click(function () {

        let message = $("#chatbox").val()
        PlayAssistant(message)

    });


    // enter press event handler on chat box
    $("#chatbox").on("keydown", function (e) {
        if (e.key === "Enter") {
            e.preventDefault();
            let message = $("#chatbox").val()
            PlayAssistant(message)
        }
    });
    ShowHideButton($("#chatbox").val());

    $("#AddContactBtn").click(function () {
        const name = $("#InputContactName").val().trim();
        const phone = $("#InputContactMobileNo").val().trim();
        if (!name || !phone) {
            window.alert("Enter both a contact name and phone number.");
            return;
        }

        eel.save_contact(name, phone)()
            .then(function (result) {
                window.alert(result.message);
                if (result.success) {
                    $("#InputContactName, #InputContactMobileNo").val("");
                }
            })
            .catch(function (error) {
                console.error("Could not save contact:", error);
                window.alert("Could not save the contact.");
            });
    });




    // Wake-word mute/unmute control
    #MuteBtn.click(function () {
        if (!window.eel || typeof eel.toggle_wakeword_mute !== "function") {
            console.error("Wake-word mute bridge unavailable");
            return;
        }
        eel.toggle_wakeword_mute()().then(function (status) {
            if (window.setAssistantStateUI) window.setAssistantStateUI(status);
        }).catch(function (err) {
            console.error("Failed to toggle mute:", err);
        });
    });

    // Initialize wake-word status indicator (backend may already be running).
    function refreshWakeWordStatus() {
        if (!window.eel || typeof eel.get_wakeword_status !== "function") return;
        eel.get_wakeword_status()().then(function (status) {
            if (window.setAssistantStateUI) window.setAssistantStateUI(status);
        }).catch(function () { /* backend not ready yet */ });
    }
    refreshWakeWordStatus();
    setInterval(refreshWakeWordStatus, 5000);

    // Chat history (MongoDB) option
    function refreshChatHistoryStatus() {
        if (!window.eel || typeof eel.get_chat_history_status !== 'function') return;
        eel.get_chat_history_status()().then(function (status) {
            var enabled = !!status.enabled;
            var connected = !!status.connected;
            var uri = !!status.uriConfigured;
            $('#ChatHistoryToggle').prop('checked', enabled);
            var msg = 'Status: ' + (enabled ? 'enabled' : 'disabled');
            msg += uri ? ' | MongoDB URI configured' : ' | MongoDB URI missing';
            if (enabled) msg += connected ? ' | connected' : ' | not connected';
            if (status.error) msg += ' | ' + status.error;
            $('#ChatHistoryStatusText').text(msg);
        }).catch(function (err) {
            $('#ChatHistoryStatusText').text('Status: unavailable');
            console.error(err);
        });
    }

    $('#ChatHistoryToggle').on('change', function () {
        var enabled = $(this).is(':checked');
        if (!window.eel || typeof eel.set_chat_history_enabled !== 'function') return;
        eel.set_chat_history_enabled(enabled)().then(function () {
            refreshChatHistoryStatus();
        }).catch(function (err) {
            console.error('Could not update chat history setting', err);
            refreshChatHistoryStatus();
        });
    });

    $('#RefreshChatHistoryBtn').on('click', function () {
        refreshChatHistoryStatus();
    });

    $('#ClearChatHistoryBtn').on('click', function () {
        if (!window.confirm('Clear saved chat history from MongoDB?')) return;
        if (!window.eel || typeof eel.clear_chat_history !== 'function') return;
        eel.clear_chat_history()().then(function (res) {
            if (res && res.success) {
                alert('Chat history cleared.');
            } else {
                alert('Could not clear chat history.');
            }
            refreshChatHistoryStatus();
        }).catch(function (err) {
            console.error(err);
            alert('Could not clear chat history.');
        });
    });

    refreshChatHistoryStatus();
});
