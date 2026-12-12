"""VIP 上报：留资后把线索推给现有 VIP 报到流程。

真实接口地址 / 入参还没确认，所以先写一个“只打日志”的假实现；
等接口确认后，换成真实 HTTP 上报即可，业务层（application）不用改。
"""

import logging

from contexts.sales_assistant.domain.ports import Lead

logger = logging.getLogger(__name__)


class FakeVipReporter:
    """假实现：只把“已上报”记到日志，不真发请求。

    红线：不打明文联系方式，只记脱敏后的前几位。
    """

    async def report(self, lead: Lead) -> None:
        masked = lead.contact[:3] + "***" if lead.contact else ""
        logger.info("vip_report", extra={"module": "sales", "contact_masked": masked})
