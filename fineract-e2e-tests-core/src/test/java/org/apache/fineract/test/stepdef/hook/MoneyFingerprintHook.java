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
package org.apache.fineract.test.stepdef.hook;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import io.cucumber.java.After;
import io.cucumber.java.Before;
import io.cucumber.java.Scenario;
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import lombok.extern.slf4j.Slf4j;
import org.apache.fineract.test.api.ApiProperties;
import org.springframework.beans.factory.annotation.Autowired;

/**
 * Saves a money fingerprint of every loan a scenario creates: the loan as the API returns it (summary, repayment
 * schedule, transactions, charges) and its journal entries. Two runs of the same scenarios on two builds can then be
 * compared with {@code money-diff/diff.py}, which shows every amount that changed, including the ones no step checks.
 * <p>
 * Off unless the environment variable {@value #OUTPUT_DIR_ENV} names an output directory. It never fails a scenario: a
 * failed read is written into the fingerprint instead.
 */
@Slf4j
public class MoneyFingerprintHook {

    static final String OUTPUT_DIR_ENV = "FINERACT_MONEY_DIFF_DIR";
    private static final int PAGE_SIZE = 100;
    private static final String API = "/fineract-provider/api/v1";

    private final Gson gson = new GsonBuilder().serializeNulls().create();

    @Autowired
    private ApiProperties apiProperties;

    private long highestLoanIdBefore = -1;

    @Before(order = 0)
    public void rememberHighestLoanId() {
        if (outputDir() == null) {
            return;
        }
        try {
            highestLoanIdBefore = highestLoanId();
        } catch (RuntimeException e) {
            log.warn("Money fingerprint: could not read the highest loan id before the scenario", e);
            highestLoanIdBefore = -1;
        }
    }

    @After(order = 20000)
    public void saveFingerprint(Scenario scenario) {
        Path dir = outputDir();
        if (dir == null) {
            return;
        }
        JsonObject fingerprint = new JsonObject();
        fingerprint.addProperty("feature", featureFileName(scenario));
        fingerprint.addProperty("line", scenario.getLine());
        fingerprint.addProperty("name", scenario.getName());
        fingerprint.addProperty("status", scenario.getStatus().name());
        JsonArray loans = new JsonArray();
        try {
            if (highestLoanIdBefore < 0) {
                throw new IllegalStateException("the highest loan id before the scenario is unknown");
            }
            for (long loanId : loanIdsAbove(highestLoanIdBefore)) {
                JsonObject loan = new JsonObject();
                loan.add("loan", get(API + "/loans/" + loanId + "?associations=repaymentSchedule,transactions,charges,multiDisburseDetails"));
                loan.add("journalEntries", journalEntries(loanId));
                loans.add(loan);
            }
        } catch (RuntimeException e) {
            log.warn("Money fingerprint: could not read the loans of scenario {}", scenario.getName(), e);
            fingerprint.addProperty("error", String.valueOf(e.getMessage()));
        }
        fingerprint.add("loans", loans);
        write(dir.resolve(featureFileName(scenario)).resolve(scenario.getLine() + ".json"), fingerprint);
    }

    private long highestLoanId() {
        JsonArray page = get(API + "/loans?orderBy=id&sortOrder=DESC&limit=1").getAsJsonObject().getAsJsonArray("pageItems");
        return page.isEmpty() ? 0 : page.get(0).getAsJsonObject().get("id").getAsLong();
    }

    private long[] loanIdsAbove(long loanId) {
        JsonArray page = get(API + "/loans?orderBy=id&sortOrder=DESC&limit=" + PAGE_SIZE).getAsJsonObject().getAsJsonArray("pageItems");
        java.util.List<Long> ids = new java.util.ArrayList<>();
        for (JsonElement item : page) {
            long id = item.getAsJsonObject().get("id").getAsLong();
            if (id > loanId) {
                ids.add(id);
            }
        }
        return ids.stream().mapToLong(Long::longValue).sorted().toArray();
    }

    private JsonArray journalEntries(long loanId) {
        JsonArray entries = new JsonArray();
        for (int offset = 0;; offset += PAGE_SIZE) {
            JsonArray page = get(API + "/journalentries?loanId=" + loanId + "&orderBy=id&sortOrder=ASC&offset=" + offset + "&limit="
                    + PAGE_SIZE).getAsJsonObject().getAsJsonArray("pageItems");
            entries.addAll(page);
            if (page.size() < PAGE_SIZE) {
                return entries;
            }
        }
    }

    private JsonElement get(String path) {
        String baseUrl = apiProperties.getBaseUrl().replaceAll("/+$", "");
        URI uri = URI.create(baseUrl + path);
        // -k: the test stack uses a self-signed certificate, as in ConnectionPoolDiagnosticsHook
        ProcessBuilder processBuilder = new ProcessBuilder("curl", "-k", "--fail", "--silent", "--show-error", "--max-time", "60", "-u",
                apiProperties.getUsername() + ":" + apiProperties.getPassword(), "-H",
                "Fineract-Platform-TenantId: " + apiProperties.getTenantId(), uri.toString());
        try {
            Process process = processBuilder.start();
            String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            String stderr = new String(process.getErrorStream().readAllBytes(), StandardCharsets.UTF_8);
            if (process.waitFor() != 0) {
                throw new IllegalStateException("GET " + path + " failed: " + stderr.strip());
            }
            return JsonParser.parseString(stdout);
        } catch (IOException e) {
            throw new IllegalStateException("GET " + path + " failed", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("GET " + path + " was interrupted", e);
        }
    }

    private void write(Path file, JsonObject fingerprint) {
        try {
            Files.createDirectories(file.getParent());
            Files.writeString(file, gson.toJson(fingerprint), StandardCharsets.UTF_8);
        } catch (IOException e) {
            log.warn("Money fingerprint: could not write {}", file, e);
        }
    }

    private static String featureFileName(Scenario scenario) {
        String uri = scenario.getUri().toString();
        return uri.substring(uri.lastIndexOf('/') + 1);
    }

    private static Path outputDir() {
        String dir = System.getenv(OUTPUT_DIR_ENV);
        return dir == null || dir.isBlank() ? null : Paths.get(dir);
    }
}
