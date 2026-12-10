/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.accounting.journalentry.service;

import static org.apache.fineract.query.QAccGlAccount.accGlAccount;
import static org.apache.fineract.query.QAccGlJournalEntry.accGlJournalEntry;
import static org.apache.fineract.query.QMOffice.mOffice;
import static org.assertj.core.api.Assertions.assertThat;

import com.querydsl.sql.SQLQueryFactory;
import java.math.BigDecimal;
import java.sql.Date;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.test.querydsl.QuerydslDatabaseTest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;
import org.springframework.transaction.annotation.Transactional;

/**
 * Runs the organization and office running balance queries of {@link JournalEntryRunningBalanceUpdateServiceImpl}
 * against a real database. Every test rolls back its fixtures.
 */
@Transactional
@RequiredArgsConstructor
@TestConstructor(autowireMode = AutowireMode.ALL)
class JournalEntryOrganizationRunningBalanceDatabaseTest extends QuerydslDatabaseTest {

    private static final long CASH_ACCOUNT = 990_101L;
    private static final long LOAN_ACCOUNT = 990_102L;
    private static final long LATER_ACCOUNT = 990_103L;
    private static final long HEAD_OFFICE = 1L;
    private static final long BRANCH_OFFICE = 990_301L;
    private static final LocalDate FIRST_DAY = LocalDate.of(2026, 1, 10);
    private static final LocalDate SECOND_DAY = LocalDate.of(2026, 1, 12);
    private static final LocalDate CUTOFF = LocalDate.of(2026, 1, 20);

    private final JdbcTemplate jdbcTemplate;
    private final SQLQueryFactory queryFactory;

    private JournalEntryRunningBalanceUpdateServiceImpl service;

    @BeforeEach
    void setUp() {
        service = new JournalEntryRunningBalanceUpdateServiceImpl(jdbcTemplate, queryFactory, null, null, null, null, null);
        insertAccount(CASH_ACCOUNT, "RB-1001");
        insertAccount(LOAN_ACCOUNT, "RB-1002");
        insertAccount(LATER_ACCOUNT, "RB-1003");
        queryFactory.insert(mOffice).set(mOffice.id, BRANCH_OFFICE).set(mOffice.name, "RB branch")
                .set(mOffice.openingDate, Date.valueOf(FIRST_DAY)).execute();

        insertEntry(990_201L, HEAD_OFFICE, CASH_ACCOUNT, FIRST_DAY, "100", "100");
        insertEntry(990_202L, HEAD_OFFICE, CASH_ACCOUNT, FIRST_DAY, "150", "150");
        insertEntry(990_203L, HEAD_OFFICE, CASH_ACCOUNT, SECOND_DAY, "175", "175");
        insertEntry(990_204L, HEAD_OFFICE, CASH_ACCOUNT, CUTOFF, "999", "999");
        insertEntry(990_205L, HEAD_OFFICE, LOAN_ACCOUNT, FIRST_DAY, "40", "40");
        insertEntry(990_206L, HEAD_OFFICE, LATER_ACCOUNT, CUTOFF, "500", "500");
        // a lower id than the head office entries of the same day, so the organization balances stay the same
        insertEntry(990_200L, BRANCH_OFFICE, CASH_ACCOUNT, FIRST_DAY, "90", "30");
    }

    @Test
    void takesTheBalanceOfEachAccountsLatestEntryBeforeTheDate() {
        assertThat(service.retrieveOrganizationRunningBalances(CUTOFF))
                .isEqualTo(Map.of(CASH_ACCOUNT, balance("175"), LOAN_ACCOUNT, balance("40")));
    }

    @Test
    void takesTheHighestIdOfTheLatestEntryDate() {
        assertThat(service.retrieveOrganizationRunningBalances(SECOND_DAY))
                .isEqualTo(Map.of(CASH_ACCOUNT, balance("150"), LOAN_ACCOUNT, balance("40")));
    }

    @Test
    void returnsNoBalanceBeforeTheFirstEntry() {
        assertThat(service.retrieveOrganizationRunningBalances(FIRST_DAY)).isEmpty();
    }

    @Test
    void returnsNoBalanceWithoutADate() {
        assertThat(service.retrieveOrganizationRunningBalances(null)).isEmpty();
    }

    @Test
    void takesTheOfficeBalanceOfEachOfficeAndAccountBeforeTheDate() {
        assertThat(service.retrieveOfficeRunningBalances(CUTOFF)).isEqualTo(Map.of(HEAD_OFFICE,
                Map.of(CASH_ACCOUNT, balance("175"), LOAN_ACCOUNT, balance("40")), BRANCH_OFFICE, Map.of(CASH_ACCOUNT, balance("30"))));
    }

    @Test
    void takesTheHighestIdOfTheLatestEntryDatePerOffice() {
        assertThat(service.retrieveOfficeRunningBalances(SECOND_DAY)).isEqualTo(Map.of(HEAD_OFFICE,
                Map.of(CASH_ACCOUNT, balance("150"), LOAN_ACCOUNT, balance("40")), BRANCH_OFFICE, Map.of(CASH_ACCOUNT, balance("30"))));
    }

    @Test
    void returnsNoOfficeBalanceBeforeTheFirstEntry() {
        assertThat(service.retrieveOfficeRunningBalances(FIRST_DAY)).isEmpty();
    }

    @Test
    void returnsNoOfficeBalanceWithoutADate() {
        assertThat(service.retrieveOfficeRunningBalances(null)).isEmpty();
    }

    private static BigDecimal balance(final String amount) {
        return new BigDecimal(amount).setScale(6);
    }

    private void insertAccount(final long id, final String glCode) {
        queryFactory.insert(accGlAccount).set(accGlAccount.id, id).set(accGlAccount.glCode, glCode).set(accGlAccount.name, glCode)
                .set(accGlAccount.classificationEnum, 1).execute();
    }

    private void insertEntry(final long id, final long officeId, final long accountId, final LocalDate entryDate,
            final String organizationRunningBalance, final String officeRunningBalance) {
        final Timestamp now = Timestamp.valueOf(entryDate.atStartOfDay());
        queryFactory.insert(accGlJournalEntry).set(accGlJournalEntry.id, id).set(accGlJournalEntry.accountId, accountId)
                .set(accGlJournalEntry.officeId, officeId).set(accGlJournalEntry.currencyCode, "USD")
                .set(accGlJournalEntry.transactionId, "RB-" + id).set(accGlJournalEntry.entryDate, Date.valueOf(entryDate))
                .set(accGlJournalEntry.submittedOnDate, Date.valueOf(entryDate)).set(accGlJournalEntry.typeEnum, 2)
                .set(accGlJournalEntry.amount, BigDecimal.TEN)
                .set(accGlJournalEntry.organizationRunningBalance, balance(organizationRunningBalance))
                .set(accGlJournalEntry.officeRunningBalance, balance(officeRunningBalance)).set(accGlJournalEntry.createdBy, 1L)
                .set(accGlJournalEntry.lastModifiedBy, 1L).set(accGlJournalEntry.createdOnUtc, now)
                .set(accGlJournalEntry.lastModifiedOnUtc, now).execute();
    }
}
