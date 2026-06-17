from __future__ import annotations


class KnowledgeService:
    def search_weather(self, location: str) -> str:
        return f"{location}今天多云，气温 22 到 28 度，适合正常出行。"

    def search_charging_stations(self) -> str:
        return "最近的可用快充站在 2.3 公里外，当前有 4 个空闲桩，我可以帮你导航过去。"

    def retrieve_vehicle_manual(self, query: str) -> str:
        if "胎压" in query or "报警" in query:
            return "根据车主手册，胎压报警通常表示某个轮胎胎压异常，建议降低车速并尽快检查轮胎。"
        if "空调" in query:
            return "根据车主手册，空调温度可在 16 到 30 度之间调节。"
        return "没有在当前车辆资料中找到可靠答案，建议查看车主手册或联系售后。"
