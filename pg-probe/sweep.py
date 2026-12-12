# -*- coding: utf-8 -*-
"""Call every GET endpoint with real ids and each of its filters, then the search endpoints, every report and every
scheduled job. Only records what happened; the comparison of the two databases is done afterwards."""
import gzip
import json
import os
import re
import sys
import time

from api import Api

OUT = sys.argv[1]
PARTS = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else {"get", "search", "reports", "campaigns", "jobs"}
api = Api(os.path.join(OUT, "calls.jsonl"))
answers = gzip.open(os.path.join(OUT, "answers.jsonl.gz"), "wt", encoding="utf-8")
known = json.load(open(os.path.join(OUT, "ids.json"), encoding="utf-8"))
ids, cv = known["ids"], known["cv"]
seen = {}  # what was asked already: its status and answer


def call(method, path, query=None, body=None, tag=""):
    key = (method, path, json.dumps(query or {}, sort_keys=True), json.dumps(body, sort_keys=True) if body else "")
    if key in seen:
        return seen[key]
    status, answer = api.call(method, path, query, body, tag=tag)
    seen[key] = (status, answer)
    size = api.calls[-1]["bytes"]
    if status == 200 and size < 60000:
        answers.write(json.dumps({"n": len(api.calls), "method": method, "path": path, "query": query or {}, "body": body, "answer": answer}) + "\n")
    return status, answer


def items(answer):
    if isinstance(answer, list):
        return answer
    if isinstance(answer, dict):
        for k in ("pageItems", "content", "data", "cashiers", "cashierTransactions"):
            if isinstance(answer.get(k), list):
                return answer[k]
            if isinstance(answer.get(k), dict) and isinstance(answer[k].get("pageItems"), list):
                return answer[k]["pageItems"]
    return []


I = {k: (str(v) if v is not None else "1") for k, v in ids.items() if not isinstance(v, dict)}
gl = ids.get("gl") or {}

# Values for path parameters: (pattern of the path, parameter, values). The first match wins.
PATH = [
    (r"^/accounts/", "type", ["share"]), (r"^/products/", "type", ["share"]), (r"^/accounts/", "accountId", [I["share"]]),
    (r"^/products/", "productId", [I["share_product"]]), (r"^/shareproduct/", "productId", [I["share_product"]]),
    (r"^/shareproduct/", "dividendId", ["1"]),
    (r"^/businessdate/", "type", ["BUSINESS_DATE"]), (r"^/codes/name", "codeName", ["Gender"]),
    (r"^/configurations/name", "name", ["maker-checker"]), (r"^/datatables", "datatable", ["dt_client_extra", "dt_loan_visits"]),
    (r"^/datatables/dt_client", "apptableId", [I["client"]]), (r"^/datatables/dt_loan", "apptableId", [I["loan"]]),
    (r"^/datatables", "datatableId", ["1"]), (r"^/externalservice", "servicename", ["S3", "SMTP", "SMS", "NOTIFICATION"]),
    (r"^/fieldconfiguration", "entity", ["ADDRESS"]), (r"^/fixeddeposit", "accountId", [I["fd"]]),
    (r"^/fixeddeposit", "fixedDepositAccountId", [I["fd"]]), (r"^/recurringdeposit", "accountId", [I["rd"]]),
    (r"^/recurringdeposit", "recurringDepositAccountId", [I["rd"]]), (r"^/recurringdeposit.*transactions/", "transactionId", ["1", "2", "3"]),
    (r"^/interoperation/accounts", "accountId", ["SV-1", "sv-2"]), (r"^/interoperation/parties", "idType", ["MSISDN", "ACCOUNT_ID"]),
    (r"^/interoperation/parties", "idValue", ["9000000001"]), (r"^/interoperation/parties", "subIdOrType", ["BUSINESS"]),
    (r"^/interoperation", "transactionCode", ["T1"]), (r"^/interoperation", "quoteCode", ["Q1"]), (r"^/interoperation", "requestCode", ["R1"]),
    (r"^/interoperation", "transferCode", ["X1"]), (r"^/jobs/", "jobName", ["LOAN_CLOSE_OF_BUSINESS", "SAVINGS_CLOSE_OF_BUSINESS"]),
    (r"^/jobs/short-name", "shortName", ["SA_PINT"]), (r"^/jobs/", "jobId", ["6"]), (r"^/(likelihood|povertyLine)", "ppiName", ["ppi_india"]),
    (r"^/working-capital-loans", "loanId", [I["wc_loan"]]), (r"^/working-capital-loans", "loanExternalId", ["WL-1", "missing"]),
    (r"^/working-capital-loans", "externalId", ["WL-1"]), (r"^/working-capital-loan-products", "externalProductId", ["WP-1"]),
    (r"^/working-capital-loan-products", "productId", [I["wc_product"]]),
    (r"^/internal/cob", "partitionSize", ["2"]), (r"^/internal/(loan|savings).*status", "statusId", ["300"]),
    (r"^/internal/loan/progressive", "loanId", [I["loan_progressive"]]), (r"^/loans/glim", "glimId", ["1"]),
    (r"^/(loans|internal/loan|external-asset-owners)", "loanId", [I["loan"], I["loan_accrual"], I["loan_progressive"]]),
    (r"^/(loans|external-asset-owners)", "loanExternalId", ["LN-1", "LN-10"]),
    (r"^/loans", "externalTransactionId", ["LT-1", "LT-10"]), (r"^/loans", "loanTransactionExternalId", ["LT-11", "LT-12"]),
    (r"^/loans", "loanChargeExternalId", ["LC-1"]), (r"^/loans/[^/]*/postdated", "installmentId", ["1"]),
    (r"^/external-asset-owners", "ownerExternalId", ["OWN-1"]), (r"^/external-asset-owners", "transferId", ["1"]),
    (r"^/external-asset-owners", "loanProductId", [I["loan_product"]]), (r"^/clients/external", "(clientExternalId|externalId)", ["CL-1", "cl-2"]),
    (r"^/clients", "transactionExternalId", ["missing"]), (r"^/clients?/", "client[iI]d", [I["client"], I["client_entity"]]),
    (r"^/offices/external", "externalId", ["OFF-N"]), (r"^/loan-originators", "externalId", ["ORG-1"]),
    (r"^/loanproducts/external", "externalProductId", ["LP-PL1"]), (r"^/savingsaccounts", "(savingsExternalId|externalId)", ["SV-1"]),
    (r"^/savingsaccounts", "transactionExternalId", ["missing"]), (r"^/savingsaccounts", "(accountId|savingsAccountId|savingsId)", [I["savings"], I["savings2"]]),
    (r"^/groups", "groupId", [I["group"], I["group2"]]), (r"^/centers", "centerId", [I["center"]]), (r"^/tellers", "tellerId", [I["teller"]]),
    (r"^/tellers", "cashierId", [I.get("cashier_id", "1")]), (r"^/surveys/scorecards", "surveyId", [I.get("survey_id", "1")]),
    (r"^/surveys/scorecards", "clientId", [I["client"]]), (r"^/surveys/", "(id|surveyId)", [I.get("survey_id", "1")]), (r"^/surveys/", "key", ["S1"]),
    (r"^/survey/", "surveyName", ["ppi_india"]), (r"^/survey/", "(clientId|entryId)", ["1"]), (r"^/tenants", "tenantId", ["default"]),
    (r"^/entitytoentitymapping", "(mapId|fromId|toId)", ["1"]), (r"^/application.wadl", "path", ["xsd0.xsd"]),
    (r"^/runreports", "reportName", ["Client Listing"]), (r"^/provisioningentries", "entryId", ["1"]),
]
# The four resources that hang under any kind of record.
KINDS = {"calendars": [("centers", I["center"]), ("groups", I["group2"]), ("groups", I["group"]), ("loans", I["loan"])],
         "documents": [("clients", I["client"])], "images": [("clients", I["client"])],
         "meetings": [("centers", I["center"]), ("groups", I["group2"])],
         "notes": [("clients", I["client"]), ("loans", I["loan"]), ("groups", I["group"]), ("savings", I["savings"])]}
cache = {}


def list_ids(path):
    if path not in cache:
        status, answer = call("GET", path, tag="list")
        found = []
        for item in items(answer)[:3]:
            if isinstance(item, dict):
                for k in ("id", "resourceId", "transactionId", "jobId", "shortName"):
                    if item.get(k) is not None:
                        found.append(str(item[k]))
                        break
        cache[path] = found or ["1"]
    return cache[path]


def resolve(path):
    """All versions of a path with its parameters filled in (a few at most)."""
    done, todo = [], [path]
    while todo:
        p = todo.pop(0)
        m = re.search(r"\{(\w+)\}", p)
        if not m:
            done.append(p)
            continue
        name, before = m.group(1), p[: m.start()]
        values = None
        for pattern, param, choice in PATH:
            if re.search(pattern, p) and re.fullmatch(param, name):
                values = choice
                break
        if values is None:
            values = list_ids(before.rstrip("/"))[:2]
        for v in values:
            todo.append(p.replace(m.group(0), str(v), 1))
    return done[:6]


DATE = {"locale": "en", "dateFormat": "yyyy-MM-dd"}
QUERY = {  # filter name: values; a pattern in SPECIAL wins
    "officeId": ["1"], "staffId": [I["staff"]], "clientId": [I["client"]], "groupId": [I["group"]], "centerId": [I["center"]], "loanId": [I["loan"]],
    "loanid": [I["loan"]], "savingsId": [I["savings"]], "savingsAccountId": [I["savings"]], "glAccountId": [str(gl.get("cash"))],
    "productId": [I["loan_product"]], "externalId": ["CL-1"], "displayName": ["Asha"], "firstName": ["Asha"], "lastName": ["Verma"], "name": ["One"],
    "accountNo": ["000000001"], "underHierarchy": ["."], "orderBy": ["id"], "sortOrder": ["DESC"], "offset": ["0"], "limit": ["2"],
    "actionName": ["CREATE"], "entityName": ["CLIENT"], "processingResult": ["1"], "status": ["active"], "associations": ["all"],
    "resourceId": ["1"], "makerId": ["1"], "checkerId": ["1"], "username": ["mifos"], "transactionId": ["1"], "entityType": ["1"],
    "entrySource": ["MANUAL", "SYSTEM"], "fields": ["id"], "exclude": ["guarantors"], "apptable": ["m_client"], "entity": ["m_client"],
    "columnFilter": ["score"], "valueFilter": ["5"], "resultColumns": ["score"], "order": ["score"], "chargeStatus": ["all", "active", "inactive"],
    "chargeAppliesTo": ["1"], "chargeTimeType": ["2"], "command": ["close"], "templateType": ["individual"], "type": ["1"], "searchParam": ["cash"],
    "usage": ["1"], "legalForm": ["1", "2"], "legalFormType": ["PERSON"], "currencyCode": ["USD"], "query": ["Asha"], "resource": ["clients"],
    "parentLoanAccountNo": ["1"], "parentGSIMAccountNo": ["1"], "parentGSIMId": ["1"], "roleId": ["1"], "transferType": ["1"], "clientName": ["Asha"],
    "fromAccountType": ["2"], "toAccountType": ["2"], "fromAccountId": [I["savings"]], "toAccountId": [I["savings2"]], "fromClientId": [I["client"]],
    "toClientId": [I["client2"]], "fromOfficeId": ["1"], "toOfficeId": ["1"], "accountDetailId": ["1"], "guarantorFundingId": ["1"],
    "reportMailingJobId": ["1"], "transferExternalId": ["TR-1"], "loanExternalId": ["LN-3"], "attributeKey": ["a"], "idempotencyKey": ["a"],
    "category": ["Loan"], "aggregateRootId": ["1"], "entryId": ["1"], "categoryId": ["1"], "typeId": ["0"], "entityId": ["0"], "calendarType": ["collection"],
    "calendarId": [I["center_calendar"]], "fromLoanOfficerId": [I["staff"]], "commandParam": ["close"], "survey": ["true"], "output": ["inline_octet"],
    "maxWidth": ["10"], "maxHeight": ["10"], "principalAmount": ["1000"], "annualInterestRate": ["5"], "tenureInMonths": ["12"],
    "interestCompoundingPeriodInMonths": ["1"], "interestPostingPeriodInMonths": ["1"], "fromAmount": ["1"], "toAmount": ["100000"], "types": ["1"],
    "frequencyNumber": ["1"], "frequencyType": ["MONTHS"], "numberOfInstallments": ["3"], "reAgeInterestHandling": ["DEFAULT"],
    "reAmortizationInterestHandling": ["DEFAULT"], "excludedTypes": ["accrual"], "page": ["0"], "size": ["2"], "sort": ["id,desc"],
    "sendingOfficeId": ["1"], "dateFormat": ["yyyy-MM-dd"], "locale": ["en"], "prodId": [I["collateral_type"]], "importDocumentId": ["1"],
    "subresourceId": ["1"], "legalformtype": ["PERSON"],
}
SPECIAL = [
    (r"^/accounttransfers", "externalId", ["1"]), (r"^/(loans)$", "externalId", ["LN-1"]), (r"^/loans$", "status", ["active", "300", "100,300"]),
    (r"^/loans$", "associations", ["all"]), (r"^/working-capital-loans$", "externalId", ["WL-1"]), (r"^/working-capital-loans$", "status", ["ACTIVE"]),
    (r"^/groups", "externalId", ["GR-1"]), (r"^/centers", "externalId", ["CE-1"]), (r"^/savingsaccounts", "externalId", ["SV-1"]),
    (r"^/clients$", "status", ["active", "pending", "closed"]), (r"^/staff$", "status", ["active", "inactive", "all"]), (r"^/client/", "status", ["true", "false"]),
    (r"^/client/", "type", [str(cv.get("ADDRESS_TYPE"))]), (r"^/(sms|email)/", "status", ["100", "200"]), (r"^/shareproduct", "status", ["100", "300"]),
    (r"^/entityDatatable", "status", ["100"]), (r"^/(v2/)?audits", "status", ["processed", "1"]), (r"^/(v2/)?audits", "processingResult", ["1", "processed"]),
    (r"^/(savingsaccounts|recurringdeposit|fixeddeposit)", "productId", [I["savings_product"], I["fd_product"], I["rd_product"]]),
    (r"^/accounts/share", "productId", [I["share_product"]]), (r"^/interestratecharts", "productId", [I["fd_product"]]),
    (r"^/interestratecharts", "associations", ["chartSlabs"]), (r"^/working-capital-loans/template", "productId", [I["wc_product"]]),
    (r"^/imports$", "entityType", ["client", "loans"]), (r"^/glaccounts", "type", ["1", "2"]), (r"^/internal/externalevents", "type", ["ClientCreateBusinessEvent"]),
    (r"^/savingsaccounts/[^/]*/onhold", "orderBy", ["id", "transactionDate", "tr.id"]), (r"^/loans/template", "templateType", ["individual", "group", "jlg", "collateral", "jlgbulk"]),
    (r"^/loans/[^/]*/transactions/template", "command", ["repayment", "waiveinterest", "writeoff", "close", "close-rescheduled", "disburse", "disburseToSavings",
     "recoverypayment", "prepayLoan", "refundbycash", "refundbytransfer", "foreclosure", "creditBalanceRefund", "goodwillCredit", "charge-off", "reAge", "reAmortize",
     "downPayment", "capitalizedIncome", "buyDownFee", "interestPaymentWaiver", "merchantIssuedRefund", "payoutRefund"]),
    (r"^/loans/[^/]*/template", "templateType", ["approval", "disbursal"]), (r"^/(fixed|recurring)depositaccounts/[^/]*/template", "command", ["close", "prematureClose"]),
    (r"^/recurringdepositaccounts/.*transactions/template", "command", ["deposit", "withdrawal"]), (r"^/groups/template", "command", ["close", "transferClients"]),
    (r"^/groups/template", "center", ["true", "false"]), (r"^/centers/template", "command", ["close"]), (r"^/clients/template", "commandParam", ["close", "acceptTransfer", "reject", "withdraw"]),
    (r"^/rescheduleloans", "command", ["all", "pending", "approved", "rejected", "previewLoanReschedule"]), (r"^/search$", "resource", ["clients", "clientIdentifiers", "groups", "savings", "shares", "loans", "clients,clientIdentifiers,groups,savings,shares,loans"]),
    (r"^/search$", "query", ["Asha", "asha", "000000001", "LN-1"]), (r"^/savingsaccounts/.*transactions/search", "types", ["deposit", "withdrawal,deposit", "1"]),
    (r"^/notifications", "isRead", ["true", "false"]), (r"^/working-capital-loans/.*transactions/template", "command", ["repayment", "disburse"]),
    (r"^/standing.*", "externalId", ["1"]), (r"^/savingsaccounts/.*", "associations", ["all", "transactions", "charges"]),
]
EXTRA = [  # filters the API description leaves out
    (r"^/(clients|groups|centers|loans|savingsaccounts|fixeddepositaccounts|recurringdepositaccounts|loanproducts|savingsproducts|offices|staff|users|charges|holidays|glaccounts|funds|accountingrules|floatingrates|tellers|codes)/\d+$", {"template": "true"}),
    (r"^/(clients|groups|centers|loans|savingsaccounts|fixeddepositaccounts|recurringdepositaccounts|accountingrules|interestratecharts|glaccounts|journalentries)(/\d+)?$", {"associations": "all"}),
    (r"^/groups/\d+$", {"associations": "clientMembers,activeClientMembers,groupRoles,calendars,collectionMeetingCalendar"}),
    (r"^/centers/\d+$", {"associations": "groupMembers,collectionMeetingCalendar"}),
    (r"^/loans/\d+$", {"associations": "repaymentSchedule,transactions,charges,guarantors,collateral,notes,futureSchedule,originalSchedule,meeting,multiDisburseDetails,emiAmountVariations,linkedAccount"}),
    (r"^/(permissions|audits|makercheckers)$", {"makerCheckerable": "true"}), (r"^/(audits|makercheckers)$", {"includeJson": "true"}),
    (r"^/loanproducts(/\d+)?$", {"fields": "id,name"}), (r"^/loanproducts/template$", {"isProductMixTemplate": "true"}), (r"^/loanproducts$", {"associations": "productMixes"}),
]


def values_for(path, p):
    name, kind = p["name"], p.get("schema", {}).get("type")
    for pattern, param, choice in SPECIAL:
        if re.search(pattern, path) and param == name:
            return choice
    if p.get("schema", {}).get("enum"):
        return [str(v) for v in p["schema"]["enum"]][:3]
    if name in QUERY:
        return QUERY[name]
    low = name.lower()
    if "date" in low:
        return ["2026-01-01"] if ("from" in low or low.endswith("from")) else ["2026-12-12"]
    if kind == "boolean":
        return ["true", "false"]
    if kind in ("integer", "number"):
        return ["1"]
    return ["a"]


def with_date(query):
    return dict(query, **DATE) if any("date" in k.lower() and k != "dateFormat" for k in query) or "fromAmount" in query or "toAmount" in query else query


spec = json.loads(api.raw("GET", "/fineract-provider/fineract.json")[1])
with open(os.path.join(OUT, "fineract.json"), "w", encoding="utf-8") as f:
    json.dump(spec, f)


def sweep_endpoint(template, op):
    """The plain call, each filter alone, all filters together, and sorting by every column the list shows."""
    version = "/../v2" if template.startswith("/v2/") else ""
    inner = re.sub(r"^/v[12]", "", template)
    if re.match(r"^/\{(entityType|resourceType)\}", inner):
        kind = inner.split("/")[3]
        paths = []
        for resource, rid in KINDS.get(kind, []):
            paths += resolve(re.sub(r"^/\{\w+\}/\{\w+\}", "/%s/%s" % (resource, rid), inner))
    else:
        paths = resolve(inner)
    params = [p for p in op.get("parameters", []) if p["in"] == "query"]
    for path in paths:
        url = version + path
        status, plain = call("GET", url, tag=template)
        single = {}
        for p in params:
            choice = values_for(path, p)
            single[p["name"]] = choice[0]
            if p["name"] in ("locale", "dateFormat"):
                continue
            for v in choice:
                call("GET", url, with_date({p["name"]: v}), tag=template)
        if len(single) > 1:
            call("GET", url, with_date(single), tag=template)
            paging = {k: v for k, v in single.items() if k in ("offset", "limit", "orderBy", "sortOrder", "paged")}
            if len(paging) > 1:
                call("GET", url, paging, tag=template)
            small = {k: v for k, v in single.items() if k not in paging}
            for a, b in [("fromDate", "toDate"), ("makerDateTimeFrom", "makerDateTimeTo"), ("checkerDateTimeFrom", "checkerDateTimeTo"),
                         ("submittedOnDateFrom", "submittedOnDateTo"), ("fromSubmittedDate", "toSubmittedDate"), ("fromdate", "todate"),
                         ("fromBookingDateTime", "toBookingDateTime"), ("columnFilter", "valueFilter")]:
                if a in small and b in small:
                    pair = with_date({a: small[a], b: small[b]})
                    if a == "columnFilter":
                        pair["resultColumns"] = "score"
                    for need in ("officeId", "status"):
                        if need in small:
                            call("GET", url, dict(pair, **{need: small[need]}), tag=template)
                    call("GET", url, pair, tag=template)
        if any(p["name"] == "orderBy" for p in params):
            first = items(plain)
            columns = [k for k, v in first[0].items() if not isinstance(v, list)] if first and isinstance(first[0], dict) else []
            for column in list(dict.fromkeys(["id", "name", "displayName", "accountNo", "status"] + columns))[:40]:
                call("GET", url, {"orderBy": column, "sortOrder": "ASC", "offset": "0", "limit": "5"}, tag=template)
        for pattern, extra in EXTRA:
            if re.search(pattern, path):
                call("GET", url, extra, tag=template)


if "get" in PARTS:
    for template, ops in sorted(spec["paths"].items()):
        if "get" in ops and not template.startswith("/v1/runreports") and "downloadtemplate" not in template and "application.wadl" not in template:
            try:
                sweep_endpoint(template, ops["get"])
            except Exception as e:  # keep going: one odd answer must not stop the sweep
                print("sweep problem", template, repr(e))
    print("GET calls:", len(api.calls))

if "search" in PARTS:
    page = {"page": 0, "size": 5}
    for text in ("Asha", "asha", "9000000001", "CL-1"):
        call("POST", "/../v2/clients/search", body={"request": {"text": text}, **page}, tag="POST search clients")
    for column in ("displayName", "accountNumber", "officeName", "status"):
        call("POST", "/../v2/clients/search", body={"request": {"text": "a"}, "sorts": [{"property": column, "direction": "ASC"}], **page}, tag="POST search clients")
    call("POST", "/external-asset-owners/search", body={"request": {"text": "LN"}, **page}, tag="POST search owners")
    call("POST", "/external-asset-owners/search", body={"request": {"text": "", "effectiveFromDate": "2026-01-01", "effectiveToDate": "2027-12-31"}, **page}, tag="POST search owners")
    call("POST", "/external-asset-owners/search", body={"request": {"submittedFromDate": "2026-01-01", "submittedToDate": "2027-12-31"}, **page}, tag="POST search owners")
    call("POST", "/loans/at-date/search", body={"loanIds": [ids["loan"], ids["loan_accrual"]], "date": "2026-10-01", **DATE}, tag="POST loans at date")
    call("POST", "/loans/at-date/search/external-id", body={"externalIds": ["LN-1", "LN-3"], "date": "2026-10-01", **DATE}, tag="POST loans at date")
    for table, column, value in [("dt_client_extra", "score", "5"), ("dt_client_extra", "Nick Name", "Ash"), ("dt_client_extra", "joinedOn", "2026-01-01"),
                                 ("dt_client_extra", "active_flag", "true"), ("dt_loan_visits", "amount", "12.5"), ("dt_loan_visits", "remark", "met")]:
        for operator in ("EQ", "LIKE", "GTE", "LTE", "BTW", "IN", "NULL", "NNULL", "NLIKE", "NEQ"):
            many = [value, value] if operator in ("BTW", "IN") else ([] if operator in ("NULL", "NNULL") else [value])
            call("POST", "/datatables/%s/query" % table, body={"request": {"columnFilters": [{"column": column, "filters": [{"operator": operator, "values": many}]}],
                 "resultColumns": [column]}, **DATE, **page}, tag="POST datatable query")
    for operator, values in [("GTE", ["1"]), ("BTW", ["1", "90000"]), ("EQ", ["5000"])]:
        call("POST", "/savingsaccounts/%s/transactions/query" % I["savings"], body={"request": {"baseQuery": {"columnFilters": [{"column": "amount", "filters": [
            {"operator": operator, "values": values}]}], "resultColumns": ["id", "amount", "transaction_date"]}}, **DATE, **page}, tag="POST savings query")
    for options in [{"loanStatus": ["active", "overpaid", "arrears"], "loanProducts": [int(I["loan_product"])], "offices": [1]},
                    {"loanStatus": ["all"], "loanFromDate": "2026-01-01", "loanToDate": "2026-12-12"},
                    {"loanStatus": ["all"], "includeOutStandingAmountPercentage": True, "outStandingAmountPercentageCondition": "between",
                     "minOutStandingAmountPercentage": 1, "maxOutStandingAmountPercentage": 99},
                    {"loanStatus": ["all"], "includeOutStandingAmountPercentage": True, "outStandingAmountPercentageCondition": ">", "outStandingAmountPercentage": 10},
                    {"loanStatus": ["all"], "includeOutstandingAmount": True, "outstandingAmountCondition": "between", "minOutstandingAmount": 1, "maxOutstandingAmount": 99999},
                    {"loanStatus": ["all"], "includeOutstandingAmount": True, "outstandingAmountCondition": ">", "outstandingAmount": 10}]:
        for entity in (["loans"], ["clients"]):
            for how in (["summary"], ["listData"]):
                call("POST", "/search/advance", body=dict({"entities": entity, "loanDateOption": "approvalDate", "locale": "en", "dateFormat": "yyyy-MM-dd"}, **options), tag="POST search advance")
    for kind, path in [("centers", "/centers/%s" % I["center"]), ("groups", "/groups/%s" % I["group"])]:
        for day in ("2026-03-02", "2026-04-06"):
            call("POST", path, {"command": "generateCollectionSheet"}, {"calendarId": ids.get("center_calendar"), "transactionDate": day, **DATE}, tag="POST collection sheet")
    call("POST", "/collectionsheet", {"command": "generateCollectionSheet"}, {"transactionDate": "2026-03-02", "officeId": 1, **DATE}, tag="POST collection sheet")
    call("POST", "/collectionsheet", {"command": "generateCollectionSheet"}, {"transactionDate": "2026-03-02", "officeId": 1, "staffId": ids["staff"], **DATE}, tag="POST collection sheet")
    print("with searches:", len(api.calls))

REPORT_VALUES = {  # parameter name: (name in the URL, a wide value, a narrow value)
    "OfficeIdSelectOne": ("officeId", "1", I["office_branch"]), "loanOfficerIdSelectAll": ("loanOfficerId", "-1", I["staff"]),
    "currencyIdSelectAll": ("currencyId", "-1", "USD"), "fundIdSelectAll": ("fundId", "-1", I["fund"]),
    "loanProductIdSelectAll": ("loanProductId", "-1", I["loan_product"]), "loanPurposeIdSelectAll": ("loanPurposeId", "-1", str(cv.get("LoanPurpose"))),
    "parTypeSelect": ("parType", "1", "2"), "startDateSelect": ("startDate", "2026-01-01", "2026-06-01"), "endDateSelect": ("endDate", "2026-12-31", "2026-12-12"),
    "obligDateTypeSelect": ("obligDateType", "1", "2"), "SavingsAccountSubStatus": ("subStatus", "100", "200"), "SelectGLAccountNO": ("GLAccountNO", "1", "2"),
    "fromXSelect": ("fromX", "1", "5"), "toYSelect": ("toY", "400", "60"), "overdueXSelect": ("overdueX", "1", "5"), "overdueYSelect": ("overdueY", "400", "60"),
    "cycleXSelect": ("cycleX", "1", "1"), "cycleYSelect": ("cycleY", "5", "2"), "DefaultGroup": ("groupId", I["group"], I["group2"]),
    "DefaultClient": ("clientId", I["client"], I["client2"]), "DefaultLoan": ("loanId", I["loan"], I["loan_accrual"]), "SelectLoanType": ("loanType", "1", "3"),
    "DefaultSavings": ("savingsId", I["savings"], I["savings2"]), "DefaultSavingsTransactionId": ("savingsTransactionId", "1", "2"),
    "asOnDate": ("asOn", "2026-12-12", "2026-06-30"), "savingsProductIdSelectAll": ("savingsProductId", "-1", I["savings_product"]),
    "transactionId": ("transactionId", "1", "2"), "selectCenterId": ("centerId", I["center"], "-1"), "selectAccount": ("accountNo", "000000001", "1"),
}
if "reports" in PARTS:
    status, reports = call("GET", "/reports", tag="reports")
    for r in reports or []:
        wide, narrow = {}, {}
        for p in r.get("reportParameters") or []:
            entry = REPORT_VALUES.get(p.get("parameterName"))
            if not entry:
                continue
            for label in {entry[0], (p.get("reportParameterName") or entry[0])}:
                wide["R_" + label], narrow["R_" + label] = entry[1], entry[2]
        tag = "report %s useReport=%s" % (r.get("reportType"), r.get("useReport"))
        for q in (wide, narrow):
            call("GET", "/runreports/%s" % r["reportName"].replace("%", "%25").replace(" ", "%20").replace("/", "%2F"), dict(q, locale="en", dateFormat="yyyy-MM-dd"), tag=tag)
    status, template = call("GET", "/reports/template", tag="reports")
    for p in (template or {}).get("allowedParameters", []):
        for q in ({}, {"R_officeId": "1"}, {"R_officeId": "1", "R_loanOfficerId": I["staff"], "R_currencyId": "USD", "R_clientId": I["client"], "R_loanId": I["loan"]}):
            call("GET", "/runreports/%s" % p["parameterName"], dict(q, parameterType="true"), tag="report parameter")
    print("with reports:", len(api.calls))

if "campaigns" in PARTS:
    # One text-message campaign per campaign report: how many messages does each database create?
    INDIA = time.gmtime(time.time() + 5.5 * 3600)
    LONG = {"locale": "en", "dateFormat": "dd MMMM yyyy"}
    status, reports = call("GET", "/reports", tag="reports")


    def campaign(report, trigger):
        values = {"reportName": report["reportName"], "officeId": "1", "loanOfficerId": "-1", "staffId": "-1"}
        for p in report.get("reportParameters") or []:
            entry = REPORT_VALUES.get(p.get("parameterName"))
            if entry:
                values[entry[0]] = entry[1]
                values[p.get("reportParameterName") or entry[0]] = entry[1]
        body = dict(LONG, campaignName="Texts: " + report["reportName"], campaignType=1, triggerType=trigger, runReportId=report["id"],
                    message="Dear {{fullName}} {{firstname}} {{firstName}}", paramValue=values, dateTimeFormat="dd MMMM yyyy HH:mm:ss")
        status, answer = call("POST", "/smscampaigns", body=body, tag="campaign create " + report["reportName"])
        if status != 200:
            print("campaign %-50s not created: %s %s" % (report["reportName"], status, json.dumps(answer)[:300]))
            return None
        cid = answer["resourceId"]
        status, answer = call("POST", "/smscampaigns/%s" % cid, {"command": "activate"}, dict(LONG, activationDate=time.strftime("%d %B %Y", INDIA)),
                              tag="campaign activate " + report["reportName"])
        if status != 200:
            print("campaign %-50s not activated: %s %s" % (report["reportName"], status, json.dumps(answer)[:300]))
        return cid


    made = []
    for report in reports or []:
        if report.get("reportType") == "SMS" and (report.get("reportSubType") == "NonTriggered" or report["reportName"] in ("Loan Approved", "Client Activated", "Savings Activated")):
            cid = campaign(report, 1 if report.get("reportSubType") == "NonTriggered" else 3)
            if cid:
                made.append((report, cid))
    # events for the three triggered campaigns
    today = time.strftime("%Y-%m-%d", INDIA)
    st, a = call("POST", "/clients", body=dict(DATE, officeId=1, legalFormId=1, firstname="Nila", lastname="Event", mobileNo="9000000077", active=False, submittedOnDate=today), tag="event")
    new = (a or {}).get("resourceId")
    call("POST", "/clients/%s" % new, {"command": "activate"}, dict(DATE, activationDate=today), tag="event client activate")
    st, a = call("POST", "/savingsaccounts", body=dict(DATE, clientId=new, productId=ids["savings_product"], submittedOnDate=today), tag="event")
    sid = (a or {}).get("savingsId")
    call("POST", "/savingsaccounts/%s" % sid, {"command": "approve"}, dict(DATE, approvedOnDate=today), tag="event")
    call("POST", "/savingsaccounts/%s" % sid, {"command": "activate"}, dict(DATE, activatedOnDate=today), tag="event savings activate")
    st, a = call("POST", "/loans", body=dict(DATE, clientId=new, productId=ids["loan_product"], principal=1000, loanTermFrequency=6, loanTermFrequencyType=2, numberOfRepayments=6,
                 repaymentEvery=1, repaymentFrequencyType=2, interestRatePerPeriod=2, amortizationType=1, interestType=0, interestCalculationPeriodType=1,
                 transactionProcessingStrategyCode="mifos-standard-strategy", loanType="individual", expectedDisbursementDate=today, submittedOnDate=today, loanOfficerId=ids["staff"]), tag="event")
    lid = (a or {}).get("loanId")
    st, a = call("POST", "/loans/%s" % lid, {"command": "approve"}, dict(DATE, approvedOnDate=today, expectedDisbursementDate=today), tag="event loan approve")
    print("events: client %s savings %s loan %s approve %s" % (new, sid, lid, st))
    time.sleep(3)  # the triggered campaigns run after the event
    for report, cid in made:
        status, answer = call("GET", "/sms/%s/messageByStatus" % cid, {"status": "100", "offset": "0", "limit": "200"}, tag="campaign messages " + report["reportName"])
        texts = items(answer)
        first = texts[0].get("message") if texts and isinstance(texts[0], dict) else ""
        print("campaign %-50s %-12s messages: %3d  %r" % (report["reportName"], report.get("reportSubType"), len(texts), first))
    print("with campaigns:", len(api.calls))

if "jobs" in PARTS:
    status, jobs = call("GET", "/jobs", tag="jobs")
    for job in jobs or []:
        path = "/jobs/%s" % job["jobId"]
        api.call("POST", path, {"command": "executeJob"}, {}, tag="job " + job["displayName"])
        started = api.calls[-1]
        for _ in range(120):
            time.sleep(0.5)
            status, raw = api.raw("GET", "/fineract-provider/api/v1" + path)
            try:
                now = json.loads(raw)
            except ValueError:
                break
            if not now.get("currentlyRunning") and now.get("lastRunHistory"):
                break
        status, raw = api.raw("GET", "/fineract-provider/api/v1" + path + "/runhistory?offset=0&limit=1&orderBy=id&sortOrder=DESC")
        last = (items(json.loads(raw)) or [{}])[0] if status == 200 else {}
        record = {"n": started["n"], "tag": started["tag"], "method": "JOB", "path": job["displayName"], "query": {}, "status": started["status"],
                  "start": started["start"], "end": time.time(), "bytes": 0, "job": last}
        api.log.write(json.dumps(record) + "\n")
        print("%-70s %s %s" % (job["displayName"], last.get("status"), (last.get("jobRunErrorMessage") or "")[:160].replace("\n", " ")))

answers.close()
print("calls in total:", len(api.calls))
