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
package org.apache.fineract.infrastructure.creditbureau.data;

import static org.junit.jupiter.api.Assertions.assertThrows;

import lombok.RequiredArgsConstructor;
import org.apache.fineract.test.querydsl.QuerydslDatabaseTest;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.BadSqlGrammarException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;

/** Probe only, not part of the change: the query as it is on develop. */
@RequiredArgsConstructor
@TestConstructor(autowireMode = AutowireMode.ALL)
class OldCreditReportQueryProbeTest extends QuerydslDatabaseTest {

    private final JdbcTemplate jdbcTemplate;

    @Test
    void oldQueryFails() {
        final BadSqlGrammarException e = assertThrows(BadSqlGrammarException.class, () -> jdbcTemplate.queryForList(
                " select  c.id as id, c.credit_bureau_id as creditBureauId , c.national_id as nationalId from m_creditreport c  where c.creditBureauId = ? ",
                1L));
        System.out.println("OLD QUERY: " + e.getMostSpecificCause().getMessage());
    }
}
