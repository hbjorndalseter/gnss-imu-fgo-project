(gnss-imu-fgo-project) hjalmarbjorndalseter@dhcp-10-22-24-33 gnss-imu-fgo-project % printf 'MEDIUM_RAW: %s\nCOMPONENT: %s\n' "$MEDIUM_RAW" "$COMPONENT"

test -f "$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" \
 && echo "Raw data path OK" || echo "Raw data path missing or incorrect"

test -f "$COMPONENT/src/ephemeris.py" \
 && echo "Component path OK" || echo "Component path missing or incorrect"

git -C "$COMPONENT" rev-parse HEAD
MEDIUM_RAW: /Users/hjalmarbjorndalseter/Programmering/gnss-imu-fgo-project/data/UrbanNav/HK-Medium-Urban-1/raw
COMPONENT: /Users/hjalmarbjorndalseter/Programmering/RTKLIB-py
Raw data path OK
Component path OK
5d8968d85902b94e29e5b221e5f7ba35b22ca8a4
