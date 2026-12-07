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
        $('.siri-message').textillate('in');

    }

    // Display hood
    eel.expose(ShowHood)
    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#SiriWave").attr("hidden", true);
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

        $("#Loader").attr("hidden", true);
        $("#FaceAuth").attr("hidden", false);

    }
    // Hide Face auth and display Face Auth success animation
    eel.expose(hideFaceAuth)
    function hideFaceAuth() {

        $("#FaceAuth").attr("hidden", true);
        $("#FaceAuthSuccess").attr("hidden", false);

    }
    // Hide success and display welcome greeting
    eel.expose(hideFaceAuthSuccess)
    function hideFaceAuthSuccess() {

        $("#FaceAuthSuccess").attr("hidden", true);
        $("#HelloGreet").attr("hidden", false);
    }


    // Hide Start Page and display blob
    eel.expose(hideStart)
    function hideStart() {

        $("#Start").attr("hidden", true);

        setTimeout(function () {
            $("#Oval").addClass("animate__animated animate__zoomIn");

        }, 1000)
        setTimeout(function () {
            $("#Oval").attr("hidden", false);
        }, 1000)
    }
});