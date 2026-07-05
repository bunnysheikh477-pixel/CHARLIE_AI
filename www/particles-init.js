// Initialize tsParticles with a simple, lightweight configuration
if (window.tsParticles) {
    tsParticles.load("tsparticles", {
        fpsLimit: 60,
        particles: {
            number: { value: 50, density: { enable: true, area: 1000 } },
            color: { value: "#00AAFF" },
            shape: { type: "circle" },
            opacity: { value: 0.7, random: false },
            size: { value: 2.5, random: { enable: true, minimumValue: 1 } },
            links: { enable: true, distance: 150, color: "#00AAFF", opacity: 0.18, width: 1 },
            move: {
                enable: true,
                speed: 0.6,
                direction: "none",
                random: false,
                straight: false,
                outModes: { default: "out" }
            }
        },
        interactivity: {
            events: {
                onHover: { enable: true, mode: "grab" },
                onClick: { enable: true, mode: "push" }
            },
            modes: { grab: { distance: 140, links: { opacity: 0.5 } }, push: { quantity: 4 } }
        },
        detectRetina: true
    }).catch(function (err) { console.error("tsParticles load error:", err); });
} else {
    console.warn('tsParticles library not found.');
}
