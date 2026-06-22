from __future__ import annotations


class KnowledgeService:
    def search_weather(self, location: str) -> str:
        return f"{location}今天多云，气温 22 到 28 度，适合正常出行。"

    def search_charging_stations(self) -> str:
        return "最近的可用快充站在 2.3 公里外，当前有 4 个空闲桩，我可以帮你导航过去。"

    def retrieve_vehicle_manual(self, query: str) -> str:
        if "胎压" in query:
            return "根据车主手册，胎压报警通常表示某个轮胎胎压异常，建议降低车速并尽快检查轮胎。"
        if "空调" in query:
            return "根据车主手册，空调温度可在 16 到 30 度之间调节。"
        return "没有在当前车辆资料中找到可靠答案，建议查看车主手册或联系售后。"

    def plan_trip(self, destination: str) -> str:
        return (
            f"可以，我先按自驾出行帮你规划到{destination}的路线：优先选择主干高速路线，"
            "出发前确认电量或油量，途中每 2 小时安排一次休息；到达后可以先去核心景区，"
            "再根据时间安排周边轻松游玩。要不要我现在为你开始导航？"
        )

    def recommend_destination(self, preference: str) -> str:
        if "周末" in preference:
            return "周末更适合选择 1 到 2 小时车程内的目的地，优先考虑停车方便、返程压力小的景区。"
        return "我建议先确定出发城市、可用时间和偏好，我可以再帮你筛选适合的目的地。"

    def recommend_comfort_action(self, symptom: str) -> str:
        if symptom == "stuffy":
            return "车里有点闷的话，可以先提高风量或打开一点副驾车窗通风。要不要我帮你打开一点副驾车窗？"
        if symptom == "fatigue":
            return "如果你有点困，安全优先，建议尽快到服务区或安全地点休息，也可以先开窗通风、播放轻快音乐。"
        return "我可以帮你调整空调、通风或播放舒缓音乐，你想先改善哪一项？"
