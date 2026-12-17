"""Browser location request, initiated only by a user click."""

import streamlit as st

location_button = st.components.v2.component(
    "booktoss_location",
    html='<button type="button">📍 현재 위치 사용</button>',
    css='''
        button {
            font: inherit; color: var(--st-text-color); background: var(--st-background-color);
            border: 1px solid var(--st-border-color); border-radius: .5rem;
            padding: .45rem .8rem; cursor: pointer; width: 100%;
        }
        button:hover { color: var(--st-primary-color); border-color: var(--st-primary-color); }
        button:disabled { cursor: wait; opacity: .65; }
    ''',
    js='''
        export default function({ parentElement, setTriggerValue }) {
            const button = parentElement.querySelector("button");
            button.textContent = "📍 현재 위치 사용";
            button.onclick = () => {
                if (!navigator.geolocation || !window.isSecureContext) {
                    setTriggerValue("location", {error: "unavailable"});
                    return;
                }
                button.disabled = true;
                button.textContent = "위치 확인 중…";
                function finish(value) {
                    button.disabled = false;
                    button.textContent = "📍 현재 위치 사용";
                    setTriggerValue("location", value);
                }
                navigator.geolocation.getCurrentPosition(
                    ({coords}) => finish({lat: coords.latitude, lon: coords.longitude}),
                    (error) => finish({error: error.code}),
                    {enableHighAccuracy: false, timeout: 10000, maximumAge: 0}
                );
            };
        }
    ''',
)


def read_position(event):
    """Validate browser-provided coordinates before using them in calculations."""
    if not isinstance(event, dict):
        return None
    try:
        lat, lon = float(event["lat"]), float(event["lon"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return {"lat": lat, "lon": lon}
    return None
