import schedule
import time
import httpx
import math
from dataclasses import dataclass
from typing import Dict


ONUS: Dict[str, "OnuStatus"] = dict()


@dataclass
class OnuStatus:
    onu_id: str
    name: str
    mac: str
    status: str
    tx_power: float = None
    rx_power: float = None
    temperature: float = None
    id: str = None
    olt: str = None
    odp: str = None
    odp: str = None
    reboot: bool = None
    online: bool = None
    down_counter: int = None
    lon: float = None
    lat: float = None
    length: int = None
    created_at: str = None
    updated_at: str = None

    def __str__(self):
        return f"{self.onu_id} {self.name}"

    @classmethod
    def from_line(cls, line: str):
        # 0 0/4:46
        # 1 Krandon-Gunawan
        # 2 1C:78:4E:FB:E5:B0
        # 3 Up
        # 4 0101
        # 5 9127
        # 6 5
        # 7 5
        # 8 30
        # 9 0
        # 10 1540
        # 11 51.00
        # 12 3.00
        # 13 8.00
        # 14 2.11
        # 15 -24.32
        # 16 2025-12-03 03:48:50
        # 17 2025-11-10 05:46:53
        # 18 0
        # 19 25353
        # 20 0
        # 21 0',
        try:
            lined = line.split("','")
            if len(lined) < 12:
                return None
            tx_power = lined[14]
            if "." in tx_power:
                tx_power = float(tx_power)
            else:
                tx_power = None
            rx_power = lined[15]
            if "." in rx_power:
                rx_power = float(rx_power)
            else:
                rx_power = None
            temperature = lined[11]
            if "." in temperature:
                temperature = float(temperature)
            else:
                temperature = None
            return cls(
                onu_id=lined[0].strip("'"),
                name=lined[1],
                mac=lined[2],
                status=lined[3],
                tx_power=tx_power,
                rx_power=rx_power,
                temperature=temperature,
            )
        except Exception as e:
            print(f"Failed to parse {line} case {e}")
            return None

    @classmethod
    def from_lines(cls, lines: str):
        datas = dict()
        for line in lines.splitlines():
            if "','" not in line:
                continue
            dat = cls.from_line(line)
            if dat is None:
                continue
            datas[dat.onu_id] = dat
        return datas

    @classmethod
    def from_html(cls, text: str):
        try:
            _, text = text.split("var onutable=new Array(")
            text = text.split(");")[0]
        except Exception as e:
            print(f"Fail to parse html casse {e}")
            return dict()
        return cls.from_lines(text)


def get_onus():
    # https://wifi.dapurno.id/integration/onu/d9af5d22-250d-4e1a-ae9f-4e4664efd532/?format=json
    danext = "https://wifi.dapurno.id/integration/onu/d9af5d22-250d-4e1a-ae9f-4e4664efd532/?format=json&limit=50"
    while danext:
        res = httpx.get(danext)
        datas = res.json()
        if "next" in datas and datas["next"]:
            danext = datas["next"]
        else:
            danext = None
        if "results" not in datas:
            break
        for result in datas["results"]:
            data = OnuStatus(**result)
            ONUS[data.onu_id] = data


def fetch_onus():
    url = "http://192.168.0.88/onuAllPonOnuList.asp"
    authed = httpx.BasicAuth("admin", "bismillah")
    res = httpx.get(url, auth=authed)
    text = res.text
    if "var onutable=new Array(" not in text:
        return dict()
    return OnuStatus.from_html(text)


def isthesame(a, b):
    if isinstance(a, float) and isinstance(b, float) and a != b:
        return True
    if a is None and b is None:
        return False
    if a is None or b is None:
        return True
    return False


def is_updated(a: OnuStatus, b: OnuStatus):
    if a.status and a.status != b.status:
        return True
    if a.name and a.name != b.name:
        return True
    if a.mac and a.mac != b.mac:
        return True
    if a.online is not None and a.online != b.online:
        return True
    if isthesame(a.rx_power, b.rx_power):
        return True
    if isthesame(a.tx_power, b.tx_power):
        return True
    if isthesame(a.temperature, b.temperature):
        return True
    return False


def update_onu(nonu: OnuStatus, oonu: OnuStatus):
    data = {
        "olt": "d63ab302-8054-40ed-92cd-507b264597f3",
        "onu_id": nonu.onu_id,
        "name": nonu.name,
        "mac": nonu.mac,
        "status": nonu.status,
        "rx_power": nonu.rx_power,
        "tx_power": nonu.tx_power,
        "temperature": nonu.temperature,
        "online": nonu.status == "Up",
    }
    url = f"https://wifi.dapurno.id/integration/onu/d9af5d22-250d-4e1a-ae9f-4e4664efd532/{oonu.id}/"
    res = httpx.put(url, json=data)
    if res.is_success:
        pass
    return nonu


def create_onu(nonu: OnuStatus):
    data = {
        "olt": "d63ab302-8054-40ed-92cd-507b264597f3",
        "length": None,
        "odp": None,
        "onu_id": nonu.onu_id,
        "name": nonu.name,
        "mac": nonu.mac,
        "status": nonu.status,
        "rx_power": nonu.rx_power,
        "tx_power": nonu.tx_power,
        "temperature": nonu.temperature,
        "reboot": False,
        "online": nonu.status == "Up",
        # "down_counter": None,
        # "lon": None,
        # "lat": None,
        "length": 0,
    }
    url = (
        "https://wifi.dapurno.id/integration/onu/d9af5d22-250d-4e1a-ae9f-4e4664efd532/"
    )
    res = httpx.post(url, json=data)
    if res.is_success:
        ndata = res.json()
        if "id" in ndata:
            nonu.id = ndata["id"]
    return nonu


def sync_olt():
    newonus: Dict[str, OnuStatus] = fetch_onus()
    news: Dict[str, OnuStatus] = dict()
    updateds: Dict[str, OnuStatus] = dict()
    for idne, nonu in newonus.items():
        oonus = ONUS.get(idne)
        if not isinstance(oonus, OnuStatus):
            news[idne] = create_onu(nonu)
            print(f"Create {nonu} OK")
            continue
        if is_updated(nonu, oonus):
            if nonu.id is None:
                nonu.id = oonus.id
            updateds[idne] = update_onu(nonu, oonus)
            print(f"Update {nonu} OK")
            continue
    for idne, new in news.items():
        ONUS[idne] = new
    for idne, updated in updateds.items():
        ONUS[idne] = updated


if __name__ == "__main__":
    get_onus()
    sync_olt()
    time.sleep(1)
    schedule.every().hour.do(sync_olt)
    while True:
        schedule.run_pending()
        time.sleep(1)
