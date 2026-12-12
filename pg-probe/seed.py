# -*- coding: utf-8 -*-
"""Create the same sample records in a fresh Fineract: offices, accounting, products, clients, groups, loans, savings,
deposits, shares, tellers, campaigns, surveys and data tables. Every step is optional: a failure is printed and the
next step goes on. The ids go to ids.json for the sweep."""
import json
import os
import sys
import time

from api import Api

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
api = Api(os.path.join(OUT, "seed-calls.jsonl"))
ids, failed = {}, []
D = {"locale": "en", "dateFormat": "yyyy-MM-dd"}
TODAY = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 5.5 * 3600))  # the demo tenant is on Indian time


def step(name, method, path, body=None, query=None, key="resourceId"):
    if None in path.split("/") or "None" in path.split("/"):
        failed.append(name)
        print("SKIP %-34s %s" % (name, path))
        return None
    status, answer = api.call(method, path, query, body, tag="seed:" + name)
    good = 200 <= status < 300
    value = answer.get(key) if good and isinstance(answer, dict) else None
    ids[name] = value
    if good:
        print("ok   %-34s %s" % (name, value))
    else:
        failed.append(name)
        text = json.dumps(answer) if not isinstance(answer, str) else answer
        try:
            errors = answer.get("errors") or []
            text = "; ".join("%s [%s]" % (e.get("defaultUserMessage"), e.get("parameterName")) for e in errors) or text
        except AttributeError:
            pass
        print("FAIL %-34s %s %s %s" % (name, status, path, text[:700]))
    return value


def post(name, path, body=None, query=None, key="resourceId"):
    return step(name, "POST", path, body, query, key)


def put(name, path, body=None, query=None, key="resourceId"):
    return step(name, "PUT", path, body, query, key)


def get(path, query=None):
    status, answer = api.get(path, query, tag="seed:get")
    return answer if status == 200 else None


# ---- organisation -------------------------------------------------------------------------------------------------
put("currencies", "/currencies", {"currencies": ["USD", "INR", "EUR", "KES"]})
branch = post("office_branch", "/offices", {"name": "Branch North", "openingDate": "2020-01-01", "parentId": 1, "externalId": "OFF-N", **D})
sub = post("office_sub", "/offices", {"name": "sub branch", "openingDate": "2020-01-01", "parentId": branch, "externalId": "OFF-S", **D})
post("office_transaction", "/officetransactions", {"fromOfficeId": 1, "toOfficeId": branch, "currencyCode": "USD",
     "transactionAmount": 100, "transactionDate": "2026-01-02", "description": "float", **D})
staff = post("staff", "/staff", {"officeId": 1, "firstname": "Asha", "lastname": "Rao", "isLoanOfficer": True,
             "joiningDate": "2020-01-01", "isActive": True, "externalId": "ST-1", "mobileNo": "9990001111", **D})
staff2 = post("staff2", "/staff", {"officeId": 1, "firstname": "ben", "lastname": "Kumar", "isLoanOfficer": True,
              "joiningDate": "2020-01-01", "isActive": True, "externalId": "ST-2", **D})
staff3 = post("staff3", "/staff", {"officeId": branch, "firstname": "Chitra", "lastname": "Das", "isLoanOfficer": False,
              "joiningDate": "2020-01-01", "isActive": True, **D})

codes = {}
for c in get("/codes") or []:
    codes[c["name"]] = c["id"]
cv = {}
for name in ["Gender", "ClientType", "ClientClassification", "Customer Identifier", "GuarantorRelationship", "LoanCollateral",
             "LoanPurpose", "GROUPROLE", "GroupClosureReason", "ClientClosureReason", "ClientRejectReason", "ClientWithdrawReason",
             "ClientSubStatus", "LoanRescheduleReason", "ChargeOffReasons", "WriteOffReasons", "ADDRESS_TYPE", "STATE", "COUNTRY",
             "RELATIONSHIP", "MARITAL STATUS", "PROFESSION", "Constitution", "Main Business Line", "SavingsAccountBlockReasons",
             "capitalized_income_classification", "buydown_fee_classification", "LoanOriginatorType", "LoanOriginationChannelType"]:
    if name not in codes:
        print("no such code:", name)
        continue
    for i, value in enumerate(["%s One" % name[:20], "%s two" % name[:20]], 1):
        v = post("cv_%s_%d" % (name, i), "/codes/%s/codevalues" % codes[name], {"name": value, "position": i, "isActive": True},
                 key="subResourceId")
        if v:
            cv.setdefault(name, v)
fund = post("fund", "/funds", {"name": "Fund A", "externalId": "F-1"})
post("payment_type", "/paymenttypes", {"name": "Cash desk", "description": "Cash", "isCashPayment": True, "position": 2})
holiday = post("holiday", "/holidays", {"name": "Diwali", "fromDate": "2026-11-08", "toDate": "2026-11-09", "description": "festival",
               "reschedulingType": 2, "repaymentsRescheduledTo": "2026-11-10", "offices": [{"officeId": 1}], **D})
post("holiday_activate", "/holidays/%s" % holiday, {}, {"command": "activate"})

# ---- accounting ---------------------------------------------------------------------------------------------------
gl = {}
for key, code, kind in [("cash", "1001", 1), ("portfolio", "1002", 1), ("receivable", "1003", 1), ("suspense", "1004", 1),
                        ("overdraft", "1005", 1), ("control", "2001", 2), ("susp_l", "2002", 2), ("overpaid", "2003", 2),
                        ("payable", "2004", 2), ("tax", "2005", 2), ("provision", "2006", 2), ("equity", "3001", 3),
                        ("shares", "3002", 3), ("contra", "3003", 3), ("interest", "4001", 4), ("fees", "4002", 4),
                        ("penalties", "4003", 4), ("recovery", "4004", 4), ("deferred", "2007", 2), ("losses", "5001", 5),
                        ("savings_interest", "5002", 5), ("writeoff", "5003", 5), ("goodwill", "5004", 5)]:
    gl[key] = post("gl_" + key, "/glaccounts", {"name": "GL " + key, "glCode": code, "manualEntriesAllowed": True, "type": kind,
                   "usage": 1, "description": key})
ids["gl"] = gl
post("gl_header", "/glaccounts", {"name": "Assets", "glCode": "1000", "manualEntriesAllowed": True, "type": 1, "usage": 2})
for i, day in enumerate(["2026-01-03", "2026-02-03", "2026-11-03"], 1):
    post("journal_%d" % i, "/journalentries", {"officeId": 1, "transactionDate": day, "currencyCode": "USD", "comments": "manual %d" % i,
         "referenceNumber": "REF-%d" % i, "debits": [{"glAccountId": gl["cash"], "amount": 100 * i}],
         "credits": [{"glAccountId": gl["equity"], "amount": 100 * i}], **D}, key="transactionId")
post("accounting_rule", "/accountingrules", {"name": "Rule 1", "officeId": 1, "accountToDebit": gl["cash"], "accountToCredit": gl["equity"],
     "description": "rule"})
post("gl_closure", "/glclosures", {"officeId": sub, "closingDate": "2026-01-01", "comments": "closed", **D})
for name, activity, account in [("transfer_asset", 100, "suspense"), ("transfer_liability", 200, "susp_l"), ("dividends", 201, "payable"),
                                ("main_vault", 101, "cash"), ("teller_cash", 102, "overdraft"), ("opening", 300, "contra")]:
    post("activity_" + name, "/financialactivityaccounts", {"financialActivityId": activity, "glAccountId": gl[account]})

# ---- charges, taxes, rates ----------------------------------------------------------------------------------------
charge = {}


def add_charge(key, applies, time, **extra):
    body = {"name": "Charge " + key, "chargeAppliesTo": applies, "currencyCode": "USD", "amount": 10, "chargeTimeType": time,
            "chargeCalculationType": 1, "active": True, "locale": "en"}
    if applies == 1:
        body["chargePaymentMode"] = 0
        body["penalty"] = False
    body.update(extra)
    charge[key] = post("charge_" + key, "/charges", body)


add_charge("loan_disbursement", 1, 1)
add_charge("loan_due_date", 1, 2)
add_charge("loan_instalment", 1, 8)
add_charge("loan_overdue", 1, 9, penalty=True, feeFrequency=1, feeInterval=1)
add_charge("savings_activation", 2, 3)
add_charge("savings_due_date", 2, 2)
add_charge("savings_withdrawal", 2, 5)
add_charge("savings_annual", 2, 6, feeOnMonthDay="01 March", monthDayFormat="dd MMMM")
add_charge("savings_monthly", 2, 7, feeOnMonthDay="05 March", monthDayFormat="dd MMMM", feeInterval=1)
add_charge("savings_weekly", 2, 11, feeInterval=1)
add_charge("client", 3, 2)
add_charge("share_activation", 4, 13)
add_charge("share_purchase", 4, 14)
ids["charge"] = charge
tax = post("tax_component", "/taxes/component", {"name": "VAT", "percentage": 10, "startDate": "2026-01-01", "creditAccountType": 2,
           "creditAccountId": gl["tax"], **D})
taxgroup = post("tax_group", "/taxes/group", {"name": "Tax group", "taxComponents": [{"taxComponentId": tax, "startDate": "2026-01-01"}], **D})
post("floating_rate", "/floatingrates", {"name": "Base rate", "isBaseLendingRate": True, "isActive": True,
     "ratePeriods": [{"fromDate": "2027-01-01", "interestRate": 5, **D}]})
post("rate", "/rates", {"name": "Rate A", "percentage": 2, "productApply": 1, "active": True, "locale": "en"})
r1 = post("delinquency_range1", "/delinquency/ranges", {"classification": "Early", "minimumAgeDays": 1, "maximumAgeDays": 30, "locale": "en"})
r2 = post("delinquency_range2", "/delinquency/ranges", {"classification": "late", "minimumAgeDays": 31, "maximumAgeDays": 9999, "locale": "en"})
bucket = post("delinquency_bucket", "/delinquency/buckets", {"name": "Bucket 1", "ranges": [r1, r2]})

# ---- products -----------------------------------------------------------------------------------------------------
CASH = {"accountingRule": 2, "fundSourceAccountId": gl["cash"], "loanPortfolioAccountId": gl["portfolio"],
        "transfersInSuspenseAccountId": gl["suspense"], "interestOnLoanAccountId": gl["interest"], "incomeFromFeeAccountId": gl["fees"],
        "incomeFromPenaltyAccountId": gl["penalties"], "incomeFromRecoveryAccountId": gl["recovery"], "writeOffAccountId": gl["losses"],
        "overpaymentLiabilityAccountId": gl["overpaid"], "goodwillCreditAccountId": gl["goodwill"],
        "chargeOffExpenseAccountId": gl["losses"], "chargeOffFraudExpenseAccountId": gl["losses"],
        "incomeFromChargeOffInterestAccountId": gl["recovery"], "incomeFromChargeOffFeesAccountId": gl["recovery"],
        "incomeFromChargeOffPenaltyAccountId": gl["recovery"], "incomeFromGoodwillCreditInterestAccountId": gl["interest"],
        "incomeFromGoodwillCreditFeesAccountId": gl["fees"], "incomeFromGoodwillCreditPenaltyAccountId": gl["penalties"]}
ACCRUAL = dict(CASH, accountingRule=3, receivableInterestAccountId=gl["receivable"], receivableFeeAccountId=gl["receivable"],
               receivablePenaltyAccountId=gl["receivable"])


def loan_product(key, name, short, **extra):
    body = {"name": name, "shortName": short, "externalId": "LP-" + short, "currencyCode": "USD", "digitsAfterDecimal": 2,
            "inMultiplesOf": 0, "principal": 10000, "minPrincipal": 100, "maxPrincipal": 1000000, "numberOfRepayments": 6,
            "repaymentEvery": 1, "repaymentFrequencyType": 2, "interestRatePerPeriod": 2, "interestRateFrequencyType": 2,
            "amortizationType": 1, "interestType": 0, "interestCalculationPeriodType": 1,
            "transactionProcessingStrategyCode": "mifos-standard-strategy", "accountingRule": 1, "daysInMonthType": 1, "daysInYearType": 1,
            "isInterestRecalculationEnabled": False, "overdueDaysForNPA": 5, "locale": "en", "dateFormat": "yyyy-MM-dd"}
    body.update(extra)
    return post(key, "/loanproducts", body)


lp1 = loan_product("loan_product", "Personal Loan", "PL1", fundId=fund)
lp2 = loan_product("loan_product_cash", "farm loan", "FL2", **CASH)
lp3 = loan_product("loan_product_accrual", "Trade Loan", "TL3", delinquencyBucketId=bucket, multiDisburseLoan=True, maxTrancheCount=3, interestCalculationPeriodType=0,
                   outstandingLoanBalance=50000, disallowExpectedDisbursements=False, isArrearsBasedOnOriginalSchedule=False, **ACCRUAL)
ALLOCATION = [{"transactionType": "DEFAULT", "futureInstallmentAllocationRule": "NEXT_INSTALLMENT", "paymentAllocationOrder": [
    {"order": i, "paymentAllocationRule": r} for i, r in enumerate([
        "PAST_DUE_PENALTY", "PAST_DUE_FEE", "PAST_DUE_INTEREST", "PAST_DUE_PRINCIPAL", "DUE_PENALTY", "DUE_FEE", "DUE_INTEREST",
        "DUE_PRINCIPAL", "IN_ADVANCE_PENALTY", "IN_ADVANCE_FEE", "IN_ADVANCE_PRINCIPAL", "IN_ADVANCE_INTEREST"], 1)]}]
lp4 = loan_product("loan_product_progressive", "Progressive Loan", "PR4", loanScheduleType="PROGRESSIVE", loanScheduleProcessingType="HORIZONTAL",
                   transactionProcessingStrategyCode="advanced-payment-allocation-strategy", paymentAllocation=ALLOCATION,
                   delinquencyBucketId=bucket, enableIncomeCapitalization=True, capitalizedIncomeCalculationType="FLAT",
                   capitalizedIncomeStrategy="EQUAL_AMORTIZATION", capitalizedIncomeType="FEE",
                   deferredIncomeLiabilityAccountId=gl["deferred"], incomeFromCapitalizationAccountId=gl["fees"],
                   enableBuyDownFee=True, buyDownFeeCalculationType="FLAT", buyDownFeeStrategy="EQUAL_AMORTIZATION",
                   buyDownFeeIncomeType="FEE", merchantBuyDownFee=True, buyDownExpenseAccountId=gl["losses"],
                   incomeFromBuyDownAccountId=gl["fees"], **ACCRUAL)
post("product_mix", "/loanproducts/%s/productmix" % lp1, {"restrictedProducts": [str(lp2)]}, key="productId")

SAVINGS = {"currencyCode": "USD", "digitsAfterDecimal": 2, "inMultiplesOf": 0, "nominalAnnualInterestRate": 10,
           "interestCompoundingPeriodType": 1, "interestPostingPeriodType": 4, "interestCalculationType": 1,
           "interestCalculationDaysInYearType": 365, "accountingRule": 1, "locale": "en"}
SAVINGS_GL = {"accountingRule": 2, "savingsReferenceAccountId": gl["cash"], "overdraftPortfolioControlId": gl["overdraft"],
              "savingsControlAccountId": gl["control"], "transfersInSuspenseAccountId": gl["susp_l"],
              "interestOnSavingsAccountId": gl["savings_interest"], "writeOffAccountId": gl["writeoff"],
              "incomeFromFeeAccountId": gl["fees"], "incomeFromPenaltyAccountId": gl["penalties"], "incomeFromInterestId": gl["interest"]}
sp1 = post("savings_product", "/savingsproducts", dict(SAVINGS, name="Simple Savings", shortName="SS1", description="simple"))
sp2 = post("savings_product_cash", "/savingsproducts", dict(SAVINGS, name="gold savings", shortName="GS2", description="with accounting",
           allowOverdraft=True, overdraftLimit=1000, nominalAnnualInterestRateOverdraft=12, minOverdraftForInterestCalculation=0,
           withdrawalFeeForTransfers=False, isDormancyTrackingActive=True, daysToInactive=30, daysToDormancy=60, daysToEscheat=90, escheatLiabilityId=gl["payable"], **SAVINGS_GL))
CHART = [{"fromDate": "2020-01-01", "dateFormat": "yyyy-MM-dd", "locale": "en", "isPrimaryGroupingByAmount": False,
          "chartSlabs": [{"description": "First", "periodType": 2, "fromPeriod": 1, "toPeriod": 6, "annualInterestRate": 5, "locale": "en"},
                         {"description": "Second", "periodType": 2, "fromPeriod": 7, "annualInterestRate": 7, "locale": "en"}]}]
DEPOSIT = {"currencyCode": "USD", "digitsAfterDecimal": 2, "inMultiplesOf": 0, "locale": "en", "interestCompoundingPeriodType": 4,
           "interestPostingPeriodType": 4, "interestCalculationType": 1, "interestCalculationDaysInYearType": 365, "accountingRule": 1,
           "minDepositTerm": 6, "minDepositTermTypeId": 2, "maxDepositTerm": 10, "maxDepositTermTypeId": 3, "depositAmount": 1000,
           "preClosurePenalApplicable": True, "preClosurePenalInterest": 2, "preClosurePenalInterestOnTypeId": 1, "charts": CHART}
fdp = post("fd_product", "/fixeddepositproducts", dict(DEPOSIT, name="Fixed A", shortName="FD1", description="fixed deposit"))
rdp = post("rd_product", "/recurringdepositproducts", dict(DEPOSIT, name="Recurring A", shortName="RD1", description="recurring deposit",
           recurringFrequency=1, recurringFrequencyType=2, isMandatoryDeposit=False, minDepositAmount=100, maxDepositAmount=100000))
shp = post("share_product", "/products/share", {"name": "Shares A", "shortName": "SH1", "description": "shares", "currencyCode": "USD",
           "locale": "en", "digitsAfterDecimal": 2, "inMultiplesOf": 0, "totalShares": 10000, "sharesIssued": 10000, "unitPrice": 2,
           "minimumShares": 10, "nominalShares": 20, "maximumShares": 3000, "allowDividendCalculationForInactiveClients": True,
           "accountingRule": 2, "shareReferenceId": gl["cash"], "shareSuspenseId": gl["susp_l"], "shareEquityId": gl["shares"],
           "incomeFromFeeAccountId": gl["fees"], "minimumActivePeriodForDividends": 1, "minimumactiveperiodFrequencyType": 0,
           "lockinPeriodFrequency": 1, "lockinPeriodFrequencyType": 0, "chargesSelected": []})

# ---- clients ------------------------------------------------------------------------------------------------------
PERSON = {"legalFormId": 1, "active": True, "activationDate": "2026-01-05", "submittedOnDate": "2026-01-05", **D}
c1 = post("client", "/clients", dict(PERSON, officeId=1, firstname="Asha", lastname="Verma", externalId="CL-1", mobileNo="9000000001",
          staffId=staff, genderId=cv.get("Gender"), clientTypeId=cv.get("ClientType"), dateOfBirth="1990-12-12",
          clientClassificationId=cv.get("ClientClassification"), emailAddress="asha@example.com"))
c2 = post("client2", "/clients", dict(PERSON, officeId=1, firstname="asha", lastname="patil", externalId="cl-2", mobileNo="9000000002", staffId=staff2))
c3 = post("client_entity", "/clients", dict(PERSON, officeId=1, legalFormId=2, fullname="Sunrise Traders", externalId="CL-3",
          clientNonPersonDetails={"constitutionId": cv.get("Constitution"), "mainBusinessLineId": cv.get("Main Business Line"),
                                  "incorpNumber": "INC-1", "incorpValidityTillDate": "2030-01-01", "remarks": "entity", **D}))
c4 = post("client_pending", "/clients", {"legalFormId": 1, "active": False, "submittedOnDate": "2026-02-01", "officeId": 1,
          "firstname": "Zoya", "lastname": "Khan", "externalId": "CL-4", **D})
c5 = post("client_branch", "/clients", dict(PERSON, officeId=branch, firstname="Émile", lastname="D'Souza", externalId="CL-5"))
c6 = post("client_rejected", "/clients", {"legalFormId": 1, "active": False, "submittedOnDate": "2026-02-01", "officeId": 1,
          "firstname": "Ravi", "lastname": "Nair", **D})
post("client_reject", "/clients/%s" % c6, {"rejectionDate": "2026-02-02", "rejectionReasonId": cv.get("ClientRejectReason"), **D}, {"command": "reject"})
post("client_transfer", "/clients/%s" % c5, {"destinationOfficeId": 1, "transferDate": "2026-03-01", "note": "moving", **D}, {"command": "proposeTransfer"})
idtypes = get("/clients/%s/identifiers/template" % c1) or {}
first_type = (idtypes.get("allowedDocumentTypes") or [{"id": None}])[0]["id"]
post("identifier", "/clients/%s/identifiers" % c1, {"documentTypeId": first_type, "documentKey": "P-123", "description": "passport", "status": "Active"})
post("family", "/clients/%s/familymembers" % c1, {"firstName": "Meera", "lastName": "Verma", "relationshipId": cv.get("RELATIONSHIP"),
     "genderId": cv.get("Gender"), "maritalStatusId": cv.get("MARITAL STATUS"), "professionId": cv.get("PROFESSION"), "age": 30,
     "isDependent": True, "dateOfBirth": "1996-01-01", "mobileNumber": "9000000009", **D})
post("address", "/client/%s/addresses" % c1, {"street": "Main", "addressLine1": "1 Main Street", "city": "Pune",
     "stateProvinceId": cv.get("STATE"), "countryId": cv.get("COUNTRY"), "postalCode": "411001", "isActive": True,
     "addressTypeId": cv.get("ADDRESS_TYPE")}, {"type": cv.get("ADDRESS_TYPE")})
post("client_note", "/clients/%s/notes" % c1, {"note": "First note"})
cc = post("client_charge", "/clients/%s/charges" % c1, {"chargeId": charge["client"], "amount": 25, "dueDate": "2026-03-01", **D})
post("client_charge_pay", "/clients/%s/charges/%s" % (c1, cc), {"amount": 5, "transactionDate": "2026-03-02", **D}, {"command": "paycharge"})

# ---- groups and centres -------------------------------------------------------------------------------------------
center = post("center", "/centers", {"name": "Center One", "officeId": 1, "staffId": staff, "externalId": "CE-1", "active": True,
              "activationDate": "2026-01-05", "submittedOnDate": "2026-01-05", **D})
group = post("group", "/groups", {"name": "Group One", "officeId": 1, "staffId": staff, "externalId": "GR-1", "active": True, "centerId": center,
             "activationDate": "2026-01-05", "submittedOnDate": "2026-01-05", "clientMembers": [c1, c2], **D})
group2 = post("group2", "/groups", {"name": "group two", "officeId": 1, "externalId": "gr-2", "active": True,
              "activationDate": "2026-01-05", "submittedOnDate": "2026-01-05", "clientMembers": [c3], **D})
cal = post("center_calendar", "/centers/%s/calendars" % center, {"title": "Weekly meeting", "typeId": 1, "repeating": True, "frequency": 2,
           "interval": 1, "repeatsOnDay": 1, "startDate": "2026-01-05", **D})
cal2 = post("group_calendar", "/groups/%s/calendars" % group2, {"title": "Monthly meeting", "typeId": 1, "repeating": True, "frequency": 3,
            "interval": 1, "startDate": "2026-01-05", **D})
post("center_meeting", "/centers/%s/meetings" % center, {"calendarId": cal, "meetingDate": "2026-01-12",
     "clientsAttendance": [{"clientId": c1, "attendanceType": {"id": 1}}, {"clientId": c2, "attendanceType": {"id": 2}}], **D})
post("group_meeting", "/groups/%s/meetings" % group2, {"calendarId": cal2, "meetingDate": "2026-02-05",
     "clientsAttendance": [{"clientId": c3, "attendanceType": {"id": 1}}], **D})
post("group_role", "/groups/%s" % group, {"clientId": c1, "role": cv.get("GROUPROLE")}, {"command": "assignRole"})
post("group_note", "/groups/%s/notes" % group, {"note": "Group note"})

# ---- savings ------------------------------------------------------------------------------------------------------


def savings(key, product, client=None, group=None, external=None, activate=True, date="2026-01-06"):
    body = {"productId": product, "submittedOnDate": date, "externalId": external, **D}
    body.update({"clientId": client} if client else {"groupId": group})
    sid = post(key, "/savingsaccounts", body, key="savingsId")
    if sid and activate:
        post(key + "_approve", "/savingsaccounts/%s" % sid, {"approvedOnDate": date, **D}, {"command": "approve"})
        post(key + "_activate", "/savingsaccounts/%s" % sid, {"activatedOnDate": date, **D}, {"command": "activate"})
    return sid


def savings_tx(key, sid, command, date, amount, **extra):
    return post(key, "/savingsaccounts/%s/transactions" % sid, dict({"transactionDate": date, "transactionAmount": amount, "paymentTypeId": 1, **D}, **extra),
                {"command": command})


s1 = savings("savings", sp1, c1, external="SV-1")
s2 = savings("savings2", sp2, c2, external="sv-2")
s3 = savings("savings_group", sp1, group=group, external="SV-3")
s4 = savings("savings_pending", sp1, c3, external="SV-4", activate=False)
s5 = savings("savings5", sp2, c1, external="SV-5")
savings_tx("deposit1", s1, "deposit", "2026-01-06", 50000)
savings_tx("deposit2", s2, "deposit", "2026-01-08", 7000)
savings_tx("deposit3", s3, "deposit", "2026-01-09", 900)
savings_tx("withdraw1", s1, "withdrawal", "2026-02-07", 300)
savings_tx("withdraw2", s5, "withdrawal", "2026-02-07", 200)
post("savings_interest", "/savingsaccounts/%s" % s1, {}, {"command": "postInterest"})
post("savings_hold", "/savingsaccounts/%s/transactions" % s1, {"transactionDate": TODAY, "transactionAmount": 50, "reasonForBlock": "check", **D}, {"command": "holdAmount"})
post("savings_charge", "/savingsaccounts/%s/charges" % s1, {"chargeId": charge["savings_due_date"], "amount": 10, "dueDate": "2026-12-20", **D})
post("savings_charge2", "/savingsaccounts/%s/charges" % s2, {"chargeId": charge["savings_monthly"], "amount": 10, "feeOnMonthDay": "05 March",
     "monthDayFormat": "dd MMMM", "feeInterval": 1, **D})
post("savings_note", "/savings/%s/notes" % s1, {"note": "Savings note"})

# ---- fixed and recurring deposits, shares -------------------------------------------------------------------------
fd = post("fd", "/fixeddepositaccounts", {"clientId": c1, "productId": fdp, "submittedOnDate": "2026-01-06", "depositAmount": 5000,
          "depositPeriod": 12, "depositPeriodFrequencyId": 2, "externalId": "FD-1", "linkAccountId": s1, "transferInterestToSavings": True, **D}, key="savingsId")
post("fd_approve", "/fixeddepositaccounts/%s" % fd, {"approvedOnDate": "2026-01-06", **D}, {"command": "approve"})
post("fd_activate", "/fixeddepositaccounts/%s" % fd, {"activatedOnDate": "2026-01-06", **D}, {"command": "activate"})
rd = post("rd", "/recurringdepositaccounts", {"clientId": c2, "productId": rdp, "submittedOnDate": "2026-01-06", "mandatoryRecommendedDepositAmount": 200,
          "depositPeriod": 12, "depositPeriodFrequencyId": 2, "isCalendarInherited": False, "recurringFrequency": 1, "recurringFrequencyType": 2,
          "expectedFirstDepositOnDate": "2026-02-01", "externalId": "RD-1", **D}, key="savingsId")
post("rd_approve", "/recurringdepositaccounts/%s" % rd, {"approvedOnDate": "2026-01-06", **D}, {"command": "approve"})
post("rd_activate", "/recurringdepositaccounts/%s" % rd, {"activatedOnDate": "2026-01-06", **D}, {"command": "activate"})
post("rd_deposit", "/recurringdepositaccounts/%s/transactions" % rd, {"transactionDate": "2026-02-01", "transactionAmount": 200, "paymentTypeId": 1, **D}, {"command": "deposit"})
share = post("share", "/accounts/share", {"clientId": c1, "productId": shp, "requestedShares": 25, "externalId": "SH-1", "submittedDate": "2026-01-06",
             "minimumActivePeriod": 1, "minimumActivePeriodFrequencyType": 0, "lockinPeriodFrequency": 1, "lockinPeriodFrequencyType": 0,
             "applicationDate": "2026-01-06", "allowDividendCalculationForInactiveClients": True, "savingsAccountId": s1, "charges": [], **D})
post("share_approve", "/accounts/share/%s" % share, {"approvedDate": "2026-01-06", "note": "ok", **D}, {"command": "approve"})
post("share_activate", "/accounts/share/%s" % share, {"activatedDate": "2026-01-06", **D}, {"command": "activate"})
post("share_more", "/accounts/share/%s" % share, {"requestedDate": "2026-03-01", "requestedShares": 15, **D}, {"command": "applyadditionalshares"})
dividend = post("dividend", "/shareproduct/%s/dividend" % shp, {"dividendPeriodStartDate": "2026-01-01", "dividendPeriodEndDate": "2026-06-30",
                "dividendAmount": 100, **D}, key="subResourceId")

# ---- loans --------------------------------------------------------------------------------------------------------
collateral = post("collateral_type", "/collateral-management", {"name": "Gold", "quality": "24k", "basePrice": 100, "unitType": "gram", "pctToBase": 80,
                  "currency": "USD", "locale": "en"})
pledge = post("client_collateral", "/clients/%s/collaterals" % c1, {"collateralId": collateral, "quantity": 100, "locale": "en"})


def loan(key, product, client=None, group=None, kind="individual", external=None, approve=True, disburse=True, date="2026-02-02", amount=6000, paid=None, **extra):
    body = {"productId": product, "principal": amount, "loanTermFrequency": 6, "loanTermFrequencyType": 2, "numberOfRepayments": 6,
            "repaymentEvery": 1, "repaymentFrequencyType": 2, "interestRatePerPeriod": 2, "amortizationType": 1, "interestType": 0,
            "interestCalculationPeriodType": 1, "transactionProcessingStrategyCode": "mifos-standard-strategy", "loanType": kind,
            "expectedDisbursementDate": date, "submittedOnDate": date, "externalId": external, "loanOfficerId": staff,
            "loanPurposeId": cv.get("LoanPurpose"), "fundId": fund, **D}
    if client:
        body["clientId"] = client
    if group:
        body["groupId"] = group
    body.update(extra)
    lid = post(key, "/loans", {k: v for k, v in body.items() if v is not None}, key="loanId")
    if lid and approve:
        post(key + "_approve", "/loans/%s" % lid, {"approvedOnDate": date, "approvedLoanAmount": amount, "expectedDisbursementDate": date, **D}, {"command": "approve"})
        if disburse:
            post(key + "_disburse", "/loans/%s" % lid, {"actualDisbursementDate": date, "transactionAmount": paid or amount, "paymentTypeId": 1, **D}, {"command": "disburse"})
    return lid


def loan_tx(key, lid, command, date, amount=None, **extra):
    body = {"transactionDate": date, **D}
    if amount is not None:
        body["transactionAmount"] = amount
        body["paymentTypeId"] = 1
    body.update(extra)
    return post(key, "/loans/%s/transactions" % lid, body, {"command": command})


l1 = loan("loan", lp1, c1, external="LN-1", linkAccountId=s1, collateral=[{"clientCollateralId": pledge, "quantity": 80}],
          charges=[{"chargeId": charge["loan_due_date"], "amount": 15, "dueDate": "2026-05-01"}])
loan_tx("loan_repay", l1, "repayment", "2026-03-02", 1100, externalId="LT-1", note="paid")
post("loan_charge", "/loans/%s/charges" % l1, {"chargeId": charge["loan_due_date"], "amount": 20, "dueDate": "2026-06-01", "externalId": "LC-1", **D})
post("loan_note", "/loans/%s/notes" % l1, {"note": "Loan note"})
post("loan_guarantor", "/loans/%s/guarantors" % l1, {"guarantorTypeId": 1, "clientRelationshipTypeId": cv.get("GuarantorRelationship"),
     "entityId": c2, "savingsId": s2, "amount": 100, "locale": "en"})
post("loan_guarantor_external", "/loans/%s/guarantors" % l1, {"guarantorTypeId": 3, "clientRelationshipTypeId": cv.get("GuarantorRelationship"),
     "firstname": "Gopal", "lastname": "Iyer", "dob": "1980-01-01", **D})
l2 = loan("loan_cash", lp2, c2, external="ln-2")
loan_tx("loan_cash_payoff", l2, "repayment", "2026-08-03", 6720)
l3 = loan("loan_accrual", lp3, c1, external="LN-3", date="2026-06-01", maxOutstandingLoanBalance=50000, interestCalculationPeriodType=0,
          disbursementData=[{"expectedDisbursementDate": "2026-06-01", "principal": 6000, "approvedPrincipal": 6000}])
loan_tx("loan_accrual_repay", l3, "repayment", "2026-07-01", 1100, externalId="LT-3")
loan_tx("loan_accrual_waive", l3, "waiveinterest", "2026-08-01", 20)
l4 = loan("loan_pending", lp1, c3, external="LN-4", approve=False)
post("loan_collateral_old", "/loans/%s/collaterals" % l4, {"collateralTypeId": cv.get("LoanCollateral"), "value": 500, "description": "ring", "locale": "en"})
l5 = loan("loan_approved", lp1, c2, external="LN-5", disburse=False)
l6 = loan("loan_group", lp1, group=group, kind="group", external="LN-6")
l7 = loan("loan_jlg", lp1, c1, group=group, kind="jlg", external="LN-7")
l8 = loan("loan_writeoff", lp2, c3, external="LN-8")
loan_tx("loan_writeoff_tx", l8, "writeoff", "2026-09-01")
l9 = loan("loan_chargeoff", lp3, c2, external="LN-9", date="2026-03-02", maxOutstandingLoanBalance=50000, interestCalculationPeriodType=0,
          disbursementData=[{"expectedDisbursementDate": "2026-03-02", "principal": 6000, "approvedPrincipal": 6000}])
loan_tx("loan_chargeoff_tx", l9, "charge-off", "2026-10-01", chargeOffReasonId=cv.get("ChargeOffReasons"))
l10 = loan("loan_progressive", lp4, c1, external="LN-10", date="2026-09-01", transactionProcessingStrategyCode="advanced-payment-allocation-strategy", amount=3000, paid=2500)
loan_tx("loan_progressive_repay", l10, "repayment", "2026-10-01", 550, externalId="LT-10")
loan_tx("loan_capitalized", l10, "capitalizedIncome", "2026-10-02", 30, externalId="LT-11")
loan_tx("loan_buydown", l10, "buyDownFee", "2026-10-03", 20, externalId="LT-12")
post("reschedule", "/rescheduleloans", {"loanId": l1, "rescheduleFromDate": "2026-08-02", "rescheduleReasonId": cv.get("LoanRescheduleReason"),
     "submittedOnDate": "2026-07-01", "adjustedDueDate": "2026-08-10", "rescheduleReasonComment": "late harvest", **D}, {"command": "reschedule"})
post("originator", "/loan-originators", {"externalId": "ORG-1", "name": "Origin One", "status": "ACTIVE",
     "originatorTypeId": cv.get("LoanOriginatorType"), "channelTypeId": cv.get("LoanOriginationChannelType")})
own = post("asset_owner_sale", "/external-asset-owners/transfers/loans/%s" % l3, {"ownerExternalId": "OWN-1", "transferExternalId": "TR-1",
           "settlementDate": "2026-12-20", "purchasePriceRatio": "1.0", **D}, {"command": "sale"})

# ---- transfers and standing instructions --------------------------------------------------------------------------
post("transfer", "/accounttransfers", {"fromOfficeId": 1, "fromClientId": c1, "fromAccountType": 2, "fromAccountId": s1, "toOfficeId": 1,
     "toClientId": c2, "toAccountType": 2, "toAccountId": s2, "transferDate": "2026-03-01", "transferAmount": 10, "transferDescription": "gift", **D})
post("transfer_loan", "/accounttransfers", {"fromOfficeId": 1, "fromClientId": c1, "fromAccountType": 2, "fromAccountId": s1, "toOfficeId": 1,
     "toClientId": c1, "toAccountType": 1, "toAccountId": l1, "transferDate": "2026-04-02", "transferAmount": 50, "transferDescription": "loan", **D})
post("standing", "/standinginstructions", {"name": "Pay Ben", "fromOfficeId": 1, "fromClientId": c1, "fromAccountType": 2, "fromAccountId": s1,
     "toOfficeId": 1, "toClientId": c2, "toAccountType": 2, "toAccountId": s2, "transferType": 1, "priority": 1, "status": 1, "instructionType": 1,
     "amount": 5, "validFrom": "2026-03-01", "recurrenceType": 1, "recurrenceFrequency": 1, "recurrenceInterval": 1,
     "recurrenceOnMonthDay": "01 March", "monthDayFormat": "dd MMMM", **D})

# ---- tellers ------------------------------------------------------------------------------------------------------
teller = post("teller", "/tellers", {"officeId": 1, "name": "Teller 1", "description": "front desk", "startDate": "2026-01-01",
              "endDate": "2027-12-31", "status": 300, **D})
post("cashier", "/tellers/%s/cashiers" % teller, {"staffId": staff, "description": "morning", "startDate": "2026-01-01", "endDate": "2026-12-31",
     "isFullDay": True, **D})
cashiers = get("/tellers/%s/cashiers" % teller) or {}
cashier = (cashiers.get("cashiers") or [{"id": None}])[0]["id"] if isinstance(cashiers, dict) else None
ids["cashier_id"] = cashier
post("cash_allocate", "/tellers/%s/cashiers/%s/allocate" % (teller, cashier), {"currencyCode": "USD", "txnAmount": 1000, "txnDate": "2026-01-02", "txnNote": "start", **D})
post("cash_settle", "/tellers/%s/cashiers/%s/settle" % (teller, cashier), {"currencyCode": "USD", "txnAmount": 100, "txnDate": "2026-01-03", "txnNote": "end", **D})

# ---- users, roles, maker checker ----------------------------------------------------------------------------------
role = post("role", "/roles", {"name": "Field officer", "description": "field"})
user = post("user", "/users", {"username": "officer1", "firstname": "Olive", "lastname": "Field", "email": "o@example.com", "officeId": 1, "staffId": staff2,
            "roles": [1], "sendPasswordToEmail": False, "password": "Abcdef1!xyz2", "repeatPassword": "Abcdef1!xyz2"})

# ---- provisioning -------------------------------------------------------------------------------------------------
cats = get("/provisioningcategory") or []
definitions, low = [], 0
for i, cat in enumerate(cats):
    high = [30, 60, 90, 99999][min(i, 3)]
    definitions.append({"categoryId": cat["id"], "categoryName": cat.get("categoryName"), "minAge": low, "maxAge": high, "provisioningPercentage": 5 * (i + 1),
                        "liabilityAccount": gl["provision"], "expenseAccount": gl["losses"]})
    low = high + 1
post("provisioning_criteria", "/provisioningcriteria", {"criteriaName": "General", "loanProducts": [{"id": lp1, "name": "Personal Loan", "includeInBorrowerCycle": False}],
     "definitions": definitions, "locale": "en"})
post("provisioning_entry", "/provisioningentries", {"date": "2026-11-30", "createjournalentries": True, **D})

# ---- reports, campaigns, hooks, templates, surveys ----------------------------------------------------------------
post("report_job", "/reportmailingjobs", {"name": "Weekly mail", "description": "mail", "startDateTime": "2026-12-28 10:00:00", "recurrence": "FREQ=DAILY",
     "emailRecipients": "a@example.com", "emailSubject": "s", "emailMessage": "m", "emailAttachmentFileFormatId": 1, "stretchyReportId": 1,
     "stretchyReportParamMap": "{}", "isActive": True, "dateFormat": "yyyy-MM-dd HH:mm:ss", "locale": "en"})
reports = get("/reports") or []
prospective = [r for r in reports if r["reportName"] == "Prospective Clients"]
sms = post("sms_campaign", "/smscampaigns", {"campaignName": "Campaign 1", "campaignType": 1, "triggerType": 1, "message": "Hi {{displayName}}",
           "runReportId": prospective[0]["id"] if prospective else None, "paramValue": {"reportName": "Prospective Clients", "officeId": "1", "loanOfficerId": "-1"},
           "locale": "en", "dateFormat": "dd MMMM yyyy", "dateTimeFormat": "dd MMMM yyyy HH:mm:ss"})
post("sms_campaign_activate", "/smscampaigns/%s" % sms, {"activationDate": "12 December 2026", "locale": "en", "dateFormat": "dd MMMM yyyy"}, {"command": "activate"})
post("sms", "/sms", {"clientId": c1, "message": "hello", "campaignId": sms})
rules = get("/email/campaign/template") or {}
post("email_campaign", "/email/campaign", {"campaignName": "Mail 1", "campaignType": 1, "emailSubject": "Hello", "emailMessage": "Hi",
     "businessRuleId": prospective[0]["id"] if prospective else 1, "paramValue": json.dumps({"reportName": "Prospective Clients", "officeId": "1", "loanOfficerId": "-1"}), "locale": "en", "dateFormat": "dd MMMM yyyy"})
post("email", "/email", {"clientId": c1, "emailSubject": "Hello", "emailMessage": "Hi there"})
post("hook", "/hooks", {"name": "Web", "isActive": True, "displayName": "Hook 1", "events": [{"actionName": "CREATE", "entityName": "FUND"}],
     "config": {"Payload URL": "http://host.docker.internal:9999/", "Content Type": "json"}})
post("template", "/templates", {"name": "Letter", "text": "Dear {{client.displayName}}", "entity": 0, "type": 0,
     "mappers": [{"mappersorder": 0, "mapperskey": "client", "mappersvalue": "clients/{{clientId}}?tenantIdentifier=default"}]})
survey = post("survey", "/surveys", {"key": "S1", "name": "Survey 1", "description": "d", "countryCode": "IN", "questionDatas": [
    {"key": "Q1", "text": "How is it?", "description": "q", "sequenceNo": 1, "responseDatas": [{"text": "good", "value": 1, "sequenceNo": 1},
                                                                                          {"text": "bad", "value": 2, "sequenceNo": 2}]}]})
surveys = get("/surveys") or []
if surveys:
    q = surveys[0]["questionDatas"][0]
    ids["survey_id"] = surveys[0]["id"]
    post("scorecard", "/surveys/scorecards/%s" % surveys[0]["id"], {"userId": 1, "clientId": c1, "createdOn": "2026-03-01T00:00:00",
         "scorecardValues": [{"questionId": q["id"], "responseId": q["responseDatas"][0]["id"], "value": 1}]})

# ---- data tables and entity checks --------------------------------------------------------------------------------
post("dt_client", "/datatables", {"datatableName": "dt_client_extra", "apptableName": "m_client", "entitySubType": "PERSON", "multiRow": False, "columns": [
    {"name": "Nick Name", "type": "String", "length": 50, "mandatory": False}, {"name": "joinedOn", "type": "Date", "mandatory": False},
    {"name": "score", "type": "Number", "mandatory": False}, {"name": "active_flag", "type": "Boolean", "mandatory": False},
    {"name": "kind", "type": "Dropdown", "code": "Gender", "mandatory": False}]}, key="resourceIdentifier")
post("dt_client_row", "/datatables/dt_client_extra/%s" % c1, {"Nick Name": "Ash", "joinedOn": "2026-01-01", "score": 5, "active_flag": True,
     "Gender_cd_kind": cv.get("Gender"), **D})
post("dt_loan", "/datatables", {"datatableName": "dt_loan_visits", "apptableName": "m_loan", "multiRow": True, "columns": [
    {"name": "visitedOn", "type": "Date", "mandatory": False}, {"name": "remark", "type": "Text", "mandatory": False},
    {"name": "amount", "type": "Decimal", "mandatory": False}, {"name": "at", "type": "DateTime", "mandatory": False}]}, key="resourceIdentifier")
post("dt_loan_row", "/datatables/dt_loan_visits/%s" % l1, {"visitedOn": "2026-03-03", "remark": "met", "amount": 12.5, **D})
post("entity_check", "/entityDatatableChecks", {"entity": "m_client", "status": 100, "datatableName": "dt_client_extra"})
post("adhoc", "/adhocquery", {"name": "Ad hoc", "query": "select 1 as a", "tableName": "m_note", "tableFields": "note", "email": "", "reportRunFrequency": 1, "isActive": True})
post("number_format", "/accountnumberformats", {"accountType": 1, "prefixType": 1})
post("chart", "/interestratecharts", {"productId": fdp, "name": "Chart B", "fromDate": "2019-01-01", "endDate": "2019-12-31", "isPrimaryGroupingByAmount": False,
     "chartSlabs": [{"description": "x", "periodType": 2, "fromPeriod": 1, "annualInterestRate": 5, "locale": "en"}], **D})

# ---- one pending maker checker request ----------------------------------------------------------------------------
put("mc_on", "/configurations/name/maker-checker", {"enabled": True})
put("mc_permission", "/permissions", {"permissions": {"CREATE_FUND": True}})
post("mc_pending", "/funds", {"name": "Fund pending", "externalId": "F-2"})
put("mc_permission_off", "/permissions", {"permissions": {"CREATE_FUND": False}})
put("mc_off", "/configurations/name/maker-checker", {"enabled": False})

# ---- working capital loans ----------------------------------------------------------------------------------------
wcp = post("wc_product", "/working-capital-loan-products", {"name": "Working capital", "shortName": "WC1", "externalId": "WP-1", "currencyCode": "USD",
           "digitsAfterDecimal": 2, "inMultiplesOf": 0, "amortizationType": "EIR", "npvDayCount": 360, "principal": 10000, "minPrincipal": 100,
           "maxPrincipal": 100000, "periodPaymentRate": 18, "repaymentEvery": 30, "repaymentFrequencyType": "DAYS", "locale": "en", "dateFormat": "yyyy-MM-dd", "accountingRule": "NONE",
           "paymentAllocation": [{"transactionType": "DEFAULT", "paymentAllocationOrder": [{"order": i, "paymentAllocationRule": r} for i, r in enumerate(
               ["DUE_PENALTY", "DUE_FEE", "DUE_PRINCIPAL", "IN_ADVANCE_PENALTY", "IN_ADVANCE_FEE", "IN_ADVANCE_PRINCIPAL"], 1)]}]})
wcl = post("wc_loan", "/working-capital-loans", {"clientId": c1, "productId": wcp, "principalAmount": 5000, "periodPaymentRate": 18, "totalPaymentVolume": 100000,
           "externalId": "WL-1", "submittedOnDate": "2026-03-01", "expectedDisbursementDate": "2026-03-01", **D})
post("wc_approve", "/working-capital-loans/%s" % wcl, {"approvedOnDate": "2026-03-01", "approvedLoanAmount": 5000, "expectedDisbursementDate": "2026-03-01", **D}, {"command": "approve"})
post("wc_disburse", "/working-capital-loans/%s" % wcl, {"actualDisbursementDate": "2026-03-01", "transactionAmount": 5000, **D}, {"command": "disburse"})

with open(os.path.join(OUT, "ids.json"), "w", encoding="utf-8") as f:
    json.dump({"ids": ids, "cv": cv, "failed": failed}, f, indent=1)
print("\nsteps that failed: %d of %d: %s" % (len(failed), len(ids), ", ".join(failed)))
