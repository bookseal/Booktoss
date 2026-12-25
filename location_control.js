export default function({ parentElement, setTriggerValue, data }) {
    const button = parentElement.querySelector("button");
    button.textContent = data;
    button.onclick = () => {
        if (!navigator.geolocation || !window.isSecureContext) {
            setTriggerValue("location", {error: "unavailable"});
            return;
        }
        button.disabled = true;
        button.textContent = "위치 확인 중…";
        function finish(value) {
            button.disabled = false;
            button.textContent = data;
            if (window.matchMedia("(max-width:768px)").matches) {
                document.querySelector('button[aria-controls="stSidebar"][aria-expanded="true"]')?.click();
            }
            setTriggerValue("location", value);
        }
        navigator.geolocation.getCurrentPosition(
            ({coords}) => finish({lat: coords.latitude, lon: coords.longitude, accuracy: coords.accuracy}),
            (error) => finish({error: error.code}),
            {enableHighAccuracy: true, timeout: 10000, maximumAge: 0}
        );
    };
}
