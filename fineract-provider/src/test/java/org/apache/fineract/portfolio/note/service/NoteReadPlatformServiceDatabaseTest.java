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
package org.apache.fineract.portfolio.note.service;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Timestamp;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.core.domain.FineractPlatformTenant;
import org.apache.fineract.infrastructure.core.service.ThreadLocalContextUtil;
import org.apache.fineract.portfolio.note.data.NoteData;
import org.apache.fineract.portfolio.note.domain.NoteType;
import org.apache.fineract.test.querydsl.QuerydslDatabaseTest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;
import org.springframework.transaction.annotation.Transactional;

/**
 * Runs the note list of {@link NoteReadPlatformService} against a real database. The notes are inserted the way the
 * {@code Note} entity writes them: with {@code created_on_utc} and without the older {@code created_date}.
 */
@RequiredArgsConstructor
@TestConstructor(autowireMode = AutowireMode.ALL)
@Import(NoteReadPlatformServiceDatabaseTest.TestConfig.class)
@Transactional
class NoteReadPlatformServiceDatabaseTest extends QuerydslDatabaseTest {

    private static final long HEAD_OFFICE_ID = 1L;
    private static final long APP_USER_ID = 1L;
    private static final long CLIENT_ID = 990_801L;
    private static final long FIRST_NOTE_ID = 990_811L;
    private static final long SECOND_NOTE_ID = 990_812L;
    private static final long THIRD_NOTE_ID = 990_813L;
    private static final long FOURTH_NOTE_ID = 990_814L;

    private final JdbcTemplate jdbcTemplate;
    private final NoteReadPlatformService noteReadPlatformService;

    // named TestConfig so the component scan of the shared TestConfiguration skips it and its beans stay in this test
    @Configuration
    static class TestConfig {

        @Bean
        NoteReadPlatformService noteReadPlatformService(final JdbcTemplate jdbcTemplate) {
            return new NoteReadPlatformServiceImpl(jdbcTemplate);
        }
    }

    @BeforeEach
    void setUp() {
        // the note mapper converts the timestamps with the time zone of the current tenant
        ThreadLocalContextUtil.setTenant(new FineractPlatformTenant(1L, "default", "Default", "UTC", null));
        insertClient();
    }

    @AfterEach
    void tearDown() {
        ThreadLocalContextUtil.reset();
    }

    @Test
    void listsTheNewestNoteFirst() {
        insertNote(FIRST_NOTE_ID, "2026-03-01 10:00:00");
        insertNote(SECOND_NOTE_ID, "2026-03-01 12:00:00");
        insertNote(THIRD_NOTE_ID, "2026-03-01 09:00:00");
        insertNote(FOURTH_NOTE_ID, "2026-03-01 11:00:00");

        assertEquals(List.of(SECOND_NOTE_ID, FOURTH_NOTE_ID, FIRST_NOTE_ID, THIRD_NOTE_ID), listedNoteIds());
    }

    @Test
    void listsTheLaterIdFirstWhenTwoNotesHaveTheSameTime() {
        insertNote(FIRST_NOTE_ID, "2026-03-01 10:00:00");
        insertNote(SECOND_NOTE_ID, "2026-03-01 10:00:00");

        assertEquals(List.of(SECOND_NOTE_ID, FIRST_NOTE_ID), listedNoteIds());
    }

    private List<Long> listedNoteIds() {
        final List<NoteData> notes = noteReadPlatformService.retrieveNotesByResource(CLIENT_ID, NoteType.CLIENT.getValue());
        return notes.stream().map(NoteData::getId).toList();
    }

    private void insertClient() {
        jdbcTemplate.update(
                "insert into m_client (id, account_no, office_id, display_name, created_by, created_on_utc, last_modified_by, "
                        + "last_modified_on_utc) values (?, ?, ?, ?, ?, current_timestamp, ?, current_timestamp)",
                CLIENT_ID, "NOTE" + CLIENT_ID, HEAD_OFFICE_ID, "Note test client", APP_USER_ID, APP_USER_ID);
    }

    private void insertNote(final long id, final String createdOn) {
        final Timestamp timestamp = Timestamp.valueOf(createdOn);
        jdbcTemplate.update(
                "insert into m_note (id, client_id, note_type_enum, note, created_by, created_on_utc, last_modified_by, "
                        + "last_modified_on_utc) values (?, ?, ?, ?, ?, ?, ?, ?)",
                id, CLIENT_ID, NoteType.CLIENT.getValue(), "Note " + id, APP_USER_ID, timestamp, APP_USER_ID, timestamp);
    }
}
