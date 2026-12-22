from typing import Dict, List

TEAM_DATA: Dict[str, Dict] = {
    "Mumbai Mavericks": {
        "short": "MMV",
        "color": "#38bdf8",
        "batters": [
            "Arjun Sharma",
            "Kabir Mehta",
            "Rohan Verma",
            "Siddharth Nair",
            "Devansh Kulkarni",
            "Vikram Joshi",
            "Harshvardhan Rao",
            "Pranav Iyer",
            "Nikhil Deshmukh",
            "Tanmay Patil",
            "Aarav Menon",
        ],
        "bowlers": [
            "Aarav Menon",
            "Tanmay Patil",
            "Nikhil Deshmukh",
            "Pranav Iyer",
            "Harshvardhan Rao",
        ],
    },
    "Bangalore Blazers": {
        "short": "BBL",
        "color": "#ef4444",
        "batters": [
            "Karthik Reddy",
            "Rishabh Bhat",
            "Aditya Gowda",
            "Shreyas Shetty",
            "Varun Krishnan",
            "Anirudh Rao",
            "Kunal Kapoor",
            "Manish Thakur",
            "Surya Narayan",
            "Deepak Chahal",
            "Zaid Khan",
        ],
        "bowlers": [
            "Zaid Khan",
            "Deepak Chahal",
            "Surya Narayan",
            "Manish Thakur",
            "Kunal Kapoor",
        ],
    },
}


def get_team_short(team_name: str) -> str:
    info = TEAM_DATA.get(team_name)
    if info:
        return info["short"]
    parts = [p[0].upper() for p in team_name.split() if p]
    return "".join(parts[:3]) or "TM"


def get_squad(team_name: str) -> List[str]:
    info = TEAM_DATA.get(team_name)
    if info:
        return list(info["batters"])
    return [f"{get_team_short(team_name)} Batter {i}" for i in range(1, 12)]


def get_bowlers(team_name: str) -> List[str]:
    info = TEAM_DATA.get(team_name)
    if info:
        return list(info["bowlers"])
    return [f"{get_team_short(team_name)} Bowler {i}" for i in range(1, 6)]

