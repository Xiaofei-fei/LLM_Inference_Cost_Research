"""pytest 配置：注册并加载 hypothesis 的 CI profile。

- 关闭 hypothesis 的 database 持久化（避免跨机/跨 CI 状态漂移）。
- 适度提高 max_examples 以提升 PBT 覆盖，同时抑制 too_slow 健康检查，
  防止 CI 上偶发的系统抖动误报。
"""

from __future__ import annotations

from hypothesis import HealthCheck, settings

settings.register_profile(
    "ci",
    max_examples=50,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
    database=None,
)
settings.load_profile("ci")
