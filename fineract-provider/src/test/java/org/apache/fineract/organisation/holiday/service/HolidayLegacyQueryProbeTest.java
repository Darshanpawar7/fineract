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
package org.apache.fineract.organisation.holiday.service;

import java.sql.Date;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.core.service.DateUtils;
import org.apache.fineract.test.querydsl.QuerydslDatabaseTest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;

// probe only, never part of the pull request: runs the replaced native query exactly as before (dates bound as strings)
@RequiredArgsConstructor
@TestConstructor(autowireMode = AutowireMode.ALL)
class HolidayLegacyQueryProbeTest extends QuerydslDatabaseTest {

    private static final long HOLIDAY_ID = 990_521L;
    private static final String LEGACY_SQL = "select h.id as id, h.name as name, h.description as description, h.from_date as fromDate, h.to_date as toDate, "
            + "h.repayments_rescheduled_to as repaymentsScheduleTO, h.rescheduling_type as reschedulingType, h.status_enum as statusEnum "
            + "from m_holiday h  join m_holiday_office hf on h.id = hf.holiday_id and hf.office_id = ? ";

    private final JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update(
                "insert into m_holiday (id, name, from_date, to_date, status_enum, processed, rescheduling_type) values (?, ?, ?, ?, ?, ?, ?)",
                HOLIDAY_ID, "Legacy probe holiday", Date.valueOf("2026-03-01"), Date.valueOf("2026-03-05"), 300, false, 2);
        jdbcTemplate.update("insert into m_holiday_office (holiday_id, office_id) values (?, ?)", HOLIDAY_ID, 1L);
    }

    @AfterEach
    void tearDown() {
        jdbcTemplate.update("delete from m_holiday_office where holiday_id = ?", HOLIDAY_ID);
        jdbcTemplate.update("delete from m_holiday where id = ?", HOLIDAY_ID);
    }

    @Test
    void legacyQueryWithoutDates() {
        run("no dates", LEGACY_SQL, 1L);
    }

    @Test
    void legacyQueryWithFromDate() {
        final DateTimeFormatter df = DateUtils.DEFAULT_DATE_FORMATTER;
        run("from date", LEGACY_SQL + "and h.from_Date >= ? ", 1L, df.format(LocalDate.of(2026, 3, 1)));
    }

    @Test
    void legacyQueryWithToDate() {
        final DateTimeFormatter df = DateUtils.DEFAULT_DATE_FORMATTER;
        run("to date", LEGACY_SQL + "and h.to_date <= ? ", 1L, df.format(LocalDate.of(2026, 3, 5)));
    }

    @Test
    void legacyQueryWithBothDates() {
        final DateTimeFormatter df = DateUtils.DEFAULT_DATE_FORMATTER;
        run("both dates", LEGACY_SQL + "and h.from_Date >= ? and h.to_date <= ? ", 1L, df.format(LocalDate.of(2026, 3, 1)),
                df.format(LocalDate.of(2026, 3, 5)));
    }

    private void run(final String label, final String sql, final Object... parameters) {
        try {
            final List<Long> ids = jdbcTemplate.query(sql, (rs, rowNum) -> rs.getLong("id"), parameters);
            System.out.println("LEGACY_PROBE_RESULT " + label + ": worked, ids=" + ids);
        } catch (RuntimeException e) {
            System.out.println("LEGACY_PROBE_RESULT " + label + ": failed, " + e.getClass().getName() + ": " + e.getMessage());
        }
    }
}
