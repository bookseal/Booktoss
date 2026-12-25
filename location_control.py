"""Browser location request, initiated only by a user click."""


def read_position(event):
    """Validate browser-provided coordinates before using them in calculations."""
    if not isinstance(event, dict):
        return None
    try:
        lat, lon = float(event["lat"]), float(event["lon"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        position = {"lat": lat, "lon": lon}
        accuracy = event.get("accuracy")
        if type(accuracy) in (float, int) and 0 < accuracy < float("inf"):
            position["accuracy"] = accuracy
        return position
    return None


def location_error_message(event):
    code = event.get("error") if isinstance(event, dict) else None
    if code == 1:
        return "위치 접근이 차단됐어요. 브라우저와 기기 설정에서 위치 권한을 허용해 주세요."
    if code == 2:
        return "기기에서 위치를 받지 못했어요. 위치 서비스와 네트워크 연결을 확인해 주세요."
    if code == 3:
        return "10초 동안 현재 위치를 찾지 못했어요. 잠시 후 다시 시도해 주세요."
    if code == "unavailable":
        return "이 환경에서는 위치를 요청할 수 없어요. 위치 기능을 지원하는 브라우저에서 HTTPS로 열어 주세요."
    return "올바른 좌표를 받지 못했어요. 다시 시도해 주세요."
