
$(document).ready(function () {

    eel.init()

    $(".text").textillate({
        loop: true,
        sync: true,
        in: {
            effect: "bounceIn"
        },
        out: {
            effect: "bounceOut"
        }

    })

    // Dynamic SiriWave: init low, pulse, and boost on mic activity
    var siriWaveInstance = null;
    var siriPulseInterval = null;
    var siriBase = { width: 800, height: 200, style: 'ios9' };

    function createSiriWave(amplitude, speed) {
        const container = document.getElementById('siri-container');
        // small gradient background for depth
        container.style.background = 'radial-gradient(circle at 30% 20%, rgba(0,170,255,0.06), transparent 30%), radial-gradient(circle at 80% 80%, rgba(123,97,255,0.04), transparent 25%)';
        container.style.borderRadius = '8px';

        // clear previous
        container.innerHTML = '';
        try {
            if (siriWaveInstance && typeof siriWaveInstance.stop === 'function') siriWaveInstance.stop();
        } catch (e) { }

        // create new SiriWave instance
        siriWaveInstance = new SiriWave({
            container: container,
            width: siriBase.width,
            height: siriBase.height,
            style: siriBase.style,
            amplitude: amplitude,
            speed: speed,
            autostart: true
        });

        return siriWaveInstance;
    }

    // gentle default wave
    createSiriWave(0.45, 0.18);

    // pulse amplitude smoothly for a living effect
    (function startPulse() {
        var t = 0;
        if (siriPulseInterval) clearInterval(siriPulseInterval);
        siriPulseInterval = setInterval(function () {
            t += 0.02;
            var amp = 0.35 + Math.abs(Math.sin(t)) * 0.25; // 0.35 -> 0.6
            var spd = 0.14 + (Math.abs(Math.sin(t * 0.6)) * 0.06);
            try {
                if (siriWaveInstance && typeof siriWaveInstance.setAmplitude === 'function') {
                    siriWaveInstance.setAmplitude(amp);
                    siriWaveInstance.setSpeed(spd);
                } else {
                    // fallback: recreate occasionally
                    createSiriWave(amp, spd);
                }
            } catch (e) { }
        }, 50);
    })();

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

    })

    $("#MicBtn").click(function () {
        eel.playassistantsound()().catch(console.error);
        $("#Oval").attr("hidden", true);
        $("#SiriWave").attr("hidden", false);
        // boost visualization for active listening
        try { createSiriWave(1.1, 0.5); } catch (e) { }
        runCommand();
    });

    function doc_keyUp(e) {
        // this would test for whichever key is 40 (down arrow) and the ctrl key at the same time

        if (e.key === 'j' && e.metaKey) {

            eel.playassistantsound()().catch(console.error);
            $("#Oval").attr("hidden", true);
            $("#SiriWave").attr("hidden", false);

            try { createSiriWave(1.1, 0.5); } catch (e) { }
            runCommand();
        }

    }
    document.addEventListener('keyup', doc_keyUp, false);

    function runCommand(message) {
        eel.allcommands(message)()
            .catch(function (error) {
                console.error("Command request failed:", error);
            })
            .finally(function () {
                $("#SiriWave").attr("hidden", true);
                try { createSiriWave(0.45, 0.18); } catch (e) { }
                $("#Oval").attr("hidden", false);
            });
    }

    // to play assisatnt 
    function PlayAssistant(message) {

        if (message != "") {

            $("#Oval").attr("hidden", true);
            $("#SiriWave").attr("hidden", false);
            try { createSiriWave(0.9, 0.35); } catch (e) { }
            runCommand(message);
            $("#chatbox").val("");
            $("#MicBtn").attr("hidden", false);
            $("#SendBtn").attr('hidden', true);

        }

    }

    // toogle fucntion to hide and display mic and send button 
    function ShowHideButton(message) {
        if (message.length == 0) {
            $("#MicBtn").attr('hidden', false);
            $("#SendBtn").attr('hidden', true);
        }
        else {
            $("#MicBtn").attr('hidden', true);
            $("#SendBtn").attr('hidden', false);
        }
    }

    // key up event handler on text box
    $("#chatbox").keyup(function () {

        let message = $("#chatbox").val();
        ShowHideButton(message)

    });

    // send button event handler
    $("#SendBtn").click(function () {

        let message = $("#chatbox").val()
        PlayAssistant(message)

    });


    // enter press event handler on chat box
    $("#chatbox").keypress(function (e) {
        let key = e.which;
        if (key == 13) {
            let message = $("#chatbox").val()
            PlayAssistant(message)
        }
    });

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


});
