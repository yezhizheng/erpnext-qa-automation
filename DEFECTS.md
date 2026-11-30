# 缺陷记录

发现日期：2026-11-05

环境：ERPNext v15（Docker 镜像 `lvxj11/erpnext:v15`，`http://localhost:8080`，账号 `administrator`）

---

## DEF-001 日期字段接受带时区偏移的 ISO 字符串，返回 HTTP 500

| 项目 | 内容 |
|---|---|
| 状态 | Open（已用 `xfail(strict=True)` 固定跟踪，修复后自动转为 XPASS 提醒） |
| 严重程度 | 中 |
| 跟踪用例 | `api/test_input_boundaries.py::test_iso_datetime_with_offset_is_rejected_cleanly` |

### 复现步骤

```http
POST /api/resource/Sales Order
Content-Type: application/json
Cookie: sid=<已登录会话>

{
  "doctype": "Sales Order",
  "customer": "<任意有效客户>",
  "transaction_date": "2026-11-05",
  "delivery_date": "2026-12-31T23:59:59+08:00",
  "items": [{"item_code": "<任意有效物料>", "qty": 1, "rate": 10}]
}
```

### 预期结果

返回 4xx 校验错误（`ValidationError`）。同类非法日期的实际表现：

| 输入 | 实际返回 |
|---|---|
| `abc` | 417 ValidationError |
| `2026-02-30` | 417 ValidationError |
| `30-02-2026` | 417 ValidationError |
| `2026-13-01` | 417 ValidationError |
| `""`（空） | 417 请输入出货日期 |
| `2026-12-31T23:59:59+08:00` | 500 OperationalError |

### 实际结果

HTTP 500，响应体：

```
pymysql.err.OperationalError: (1292, "Incorrect date value: '2026-12-31T23:59:59+08:00'
for column `_b533f5fdd65aaf8c`.`tabSales Order`.`delivery_date` at row 1")
```

`exc` 字段附带完整 Python traceback（含文件路径、库表名）。

### 影响范围

每条用例独立复现 2 次，结果稳定：

| 单据 | 字段 | 结果 |
|---|---|---|
| Sales Order | `delivery_date` | 500 |
| Sales Order | `transaction_date` | 500 |
| Sales Invoice | `posting_date` | 500 |
| Sales Invoice | `due_date` | 500 |
| Quotation | `transaction_date` | 500 |
| Quotation | `valid_till` | 500 |

合计 3 个单据、6 个 Date 字段命中，其余单据的 Date 字段未逐一验证。

### 影响评估

- 非法输入穿透到数据库层，请求以 500 结束；
- 响应回显内部堆栈、库名与表名；
- 未产生脏数据：数据库拒绝写入，报错前未落库（已通过记录数前后比对确认）。

### 规避方式

调用方统一使用 `YYYY-MM-DD` 纯日期格式。
