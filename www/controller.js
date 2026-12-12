$(document).ready(function () {

    function appendMessage(message, alignment, messageClass) {
        var chatBox = document.getElementById("chat-canvas-body");
        var row = document.createElement("div");
        var width = document.createElement("div");
        var bubble = document.createElement("div");

        row.className = "row justify-content-" + alignment + " mb-4";
        width.className = "width-size";
        bubble.className = messageClass;
        bubble.textContent = message;
        width.appendChild(bubble);
        row.appendChild(width);
        chatBox.appendChild(row);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    // Display Speak Message
    eel.expose(DisplayMessage)
    function DisplayMessage(message) {

        $(".siri-message").text(message);
        if ($.fn.textillate) {
            $('.siri-message').textillate('in');
        }

    }

    // Display hood
    eel.expose(ShowHood)
    function ShowHood() {
        $("#Oval").prop("hidden", false);
        $("#SiriWave").prop("hidden", true);
    }


    eel.expose(senderText)
    function senderText(message) {
        if (message.trim() !== "") {
            appendMessage(message, "end", "sender_message");
        }
    }

    eel.expose(receiverText)
    function receiverText(message) {
        if (message.trim() !== "") {
            appendMessage(message, "start", "receiver_message");
        }
    }
    // Hide Loader and display Face Auth animation
    eel.expose(hideLoader)
    function hideLoader() {

        $("#Loader").prop("hidden", true);
        $("#FaceAuth").prop("hidden", false);

    }
    // Hide Face auth and display Face Auth success animation
    eel.expose(hideFaceAuth)
    function hideFaceAuth() {

        $("#FaceAuth").prop("hidden", true);
        $("#FaceAuthSuccess").prop("hidden", false);

    }
    // Hide success and display welcome greeting
    eel.expose(hideFaceAuthSuccess)
    function hideFaceAuthSuccess() {

        $("#FaceAuthSuccess").prop("hidden", true);
        $("#HelloGreet").prop("hidden", false);
    }


    // Hide Start Page and display blob
    eel.expose(hideStart)
    function hideStart() {

        $("#Start").prop("hidden", true);

        setTimeout(function () {
            $("#Oval").addClass("animate__animated animate__zoomIn");

        }, 1000)
        setTimeout(function () {
            $("#Oval").prop("hidden", false);
        }, 1000)
    }


    // ---- Wake-word / assistant state integration ----
    function setAssistantStateUI(status) {
        status = status || {};
        var state = status.assistantState || 'SLEEPING';
        var wakeState = status.wakeWordState || 'stopped';
        var muted = !!status.muted;
        var lastError = status.lastError || '';
        var wakePhrase = status.wakePhrase || 'Vision, wake up!';

        var  = #AssistantStateBadge;
        .removeClass('status-sleeping status-activating status-listening status-active status-muted status-error');

        var label = state;
        if (muted) {
            .addClass('status-muted');
            label = state + ' (Muted)';
        } else if (state === 'ACTIVATING') {
            .addClass('status-activating');
        } else if (state === 'LISTENING') {
            .addClass('status-listening');
        } else if (state === 'ACTIVE') {
            .addClass('status-active');
        } else {
            .addClass('status-sleeping');
        }
        .text(label);

        #WakeWordStatusText.text('Wake word: "' + wakePhrase + '"');

        var micText = 'Mic: ';
        if (muted) micText += 'muted';
        else if (wakeState === 'listening') micText += 'listening for wake word';
        else if (wakeState === 'starting') micText += 'starting...';
        else if (wakeState === 'error') micText += 'error';
        else if (wakeState === 'stopped') micText += 'off';
        else micText += wakeState;
        if (lastError && wakeState === 'error') {
            micText += ' - ' + lastError;
        }
        #MicStatusText.text(micText);

        var  = #MuteBtn;
        .toggleClass('muted', muted);
        .attr('aria-pressed', muted ? 'true' : 'false');
        .find('i').attr('class', muted ? 'bi bi-mic-mute-fill' : 'bi bi-mic-mute');
        .attr('title', muted ? 'Unmute wake-word microphone' : 'Mute wake-word microphone');

        if (state === 'SLEEPING') {
            #Oval.css('filter', 'grayscale(0.35) brightness(0.85)');
        } else if (state === 'ACTIVATING' || state === 'LISTENING') {
            #Oval.css('filter', 'drop-shadow(0 0 10px rgba(0,255,180,0.25))');
        } else {
            #Oval.css('filter', '');
        }
    }

    window.setAssistantStateUI = setAssistantStateUI;

    eel.expose(onAssistantState)
    function onAssistantState(status) {
        setAssistantStateUI(status);
    }

    eel.expose(onWakeWordDetected)
    function onWakeWordDetected(info) {
        #Oval.prop("hidden", false);
        #SiriWave.prop("hidden", true);
        var hood = document.getElementById('JarvisHood');
        if (hood) {
            hood.classList.remove('wake-pulse');
            void hood.offsetWidth;
            hood.classList.add('wake-pulse');
        }
        if (info && info.wakePhrase) {
            console.log('Wake phrase detected:', info.wakePhrase);
        }
    }

    eel.expose(onListeningStarted)
    function onListeningStarted() {
        #Oval.prop("hidden", true);
        #SiriWave.prop("hidden", false);
        try {
            if (typeof window.createSiriWave === 'function') {
                window.createSiriWave(1.1, 0.5);
            }
        } catch (e) { }
    }

    eel.expose(playAssistantSoundFrontend)
    function playAssistantSoundFrontend() {
        try {
            if (window.eel && typeof eel.playassistantsound === 'function') {
                eel.playassistantsound()();
            }
        } catch (e) {
            console.error('Could not play assistant sound', e);
        }
    }
});
