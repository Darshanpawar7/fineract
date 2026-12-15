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
package org.apache.fineract.interoperation.service;

import lombok.RequiredArgsConstructor;
import org.apache.fineract.test.querydsl.QuerydslDatabaseTest;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;

/** Probe only, not part of the pull request: runs the old native KYC query and prints whether the database accepts it. */
@RequiredArgsConstructor
@TestConstructor(autowireMode = AutowireMode.ALL)
class InteropKycLegacyQueryProbeTest extends QuerydslDatabaseTest {

    private static final String OLD_SQL_POSTGRESQL = "select  country.code_value as nationality, c.date_of_birth as dateOfBirth, "
            + "c.mobile_no as contactPhone, gender.code_value as gender, c.email_address as email, kyc.code_value as idType, "
            + "ci.document_key as idNo, ci.\"description\" as description, country.code_value as country, a.`address_line_1`, "
            + "a.`address_line_2`, a.city, state.code_value as stateProvince, a.postal_code as postalCode, c.firstname as firstName, "
            + "c.middlename as middleName,c.lastname as lastName, c.display_name as displayName from m_client c "
            + "left join m_client_address ca on c.id=ca.client_id left join m_address a on a.id = ca.address_id "
            + "inner join m_code_value gender on gender.id=c.gender_cv_id left join m_code_value country on country.id=a.country_id "
            + "left join m_code_value state on state.id = a.state_province_id left join m_client_identifier ci on c.id=ci.client_id "
            + "left join m_code_value kyc on kyc.id = ci.document_type_id  where c.id = ?";
    private static final String OLD_SQL_MYSQL = OLD_SQL_POSTGRESQL.replace("ci.\"description\"", "ci.`description`");

    private final JdbcTemplate jdbcTemplate;

    @Test
    void runsTheOldQuery() {
        final String product = jdbcTemplate.execute(
                (org.springframework.jdbc.core.ConnectionCallback<String>) c -> c.getMetaData().getDatabaseProductName());
        // the SQL generator escaped "description" with double quotes on PostgreSQL and backticks elsewhere
        final String sql = product.toLowerCase(java.util.Locale.ROOT).contains("postgresql") ? OLD_SQL_POSTGRESQL : OLD_SQL_MYSQL;
        try {
            final int rows = jdbcTemplate.queryForList(sql, 990_799L).size();
            System.out.println("LEGACY_PROBE_RESULT " + product + ": the old query runs (" + rows + " rows)");
        } catch (org.springframework.dao.DataAccessException e) {
            System.out.println("LEGACY_PROBE_RESULT " + product + ": the old query fails: " + e.getMostSpecificCause().getMessage());
        }
    }
}
