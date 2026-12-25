-- One row per website and flight, exactly as received.
CREATE TABLE raw_reports (
    row_id INTEGER PRIMARY KEY,
    source TEXT, flight TEXT,
    sched_dep TEXT, act_dep TEXT, sched_arr TEXT, act_arr TEXT
);

-- One row per value, with the time as minutes after midnight.
CREATE TABLE readings (
    row_id INTEGER REFERENCES raw_reports,
    source TEXT, flight TEXT, field TEXT,
    raw_value TEXT, minutes INTEGER, status TEXT, note TEXT,
    PRIMARY KEY (row_id, field)
);
CREATE INDEX readings_by_flight ON readings (flight, field);

-- Websites run by the airline itself.
CREATE TABLE airline_sites (source TEXT PRIMARY KEY);

-- Answers people gave in the review workbook.
CREATE TABLE decisions (
    flight TEXT, field TEXT, minutes INTEGER, decided_by TEXT, reason TEXT,
    PRIMARY KEY (flight, field)
);
