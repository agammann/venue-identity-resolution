PRAGMA temp_store = MEMORY;

CREATE TABLE profile (
    member TEXT PRIMARY KEY NOT NULL CHECK (member <> ''),
    email TEXT, phone TEXT
);
CREATE INDEX by_email_phone ON profile(email, phone);
CREATE INDEX by_phone ON profile(phone);

CREATE TABLE guest (
    source TEXT NOT NULL CHECK (source <> ''),
    guest TEXT NOT NULL CHECK (guest <> ''),
    email TEXT, phone TEXT, invalid INTEGER NOT NULL,
    PRIMARY KEY (source, guest)
);

-- Each join contributes at most one row, even for widely shared contacts.
CREATE VIEW decisions AS
WITH by_mail AS (
    SELECT email, count(*) AS n, min(member) AS owner
    FROM profile WHERE email IS NOT NULL GROUP BY email
), by_number AS (
    SELECT phone, count(*) AS n, min(member) AS owner
    FROM profile WHERE phone IS NOT NULL GROUP BY phone
), by_pair AS (
    SELECT email, phone, count(*) AS n
    FROM profile WHERE email IS NOT NULL AND phone IS NOT NULL
    GROUP BY email, phone
), evidence AS (
    SELECT g.*, coalesce(e.n, 0) AS emails, coalesce(p.n, 0) AS phones,
           coalesce(b.n, 0) AS pairs, e.owner AS email_owner, p.owner AS phone_owner
    FROM guest g
    LEFT JOIN by_mail e ON e.email = g.email
    LEFT JOIN by_number p ON p.phone = g.phone
    LEFT JOIN by_pair b ON b.email = g.email AND b.phone = g.phone
), rules AS (
    SELECT *, CASE
        WHEN invalid THEN 'invalid'
        WHEN email IS NULL AND phone IS NULL THEN 'blank'
        WHEN emails + phones = 0 THEN 'unknown'
        WHEN emails > 0 AND phones > 0 AND pairs = 0 THEN 'conflict'
        WHEN email IS NOT NULL AND phone IS NOT NULL AND pairs = 0 THEN 'partial'
        WHEN emails = 1 OR phones = 1 THEN 'unique'
        ELSE 'shared'
    END AS reason
    FROM evidence
)
SELECT source, guest,
       CASE WHEN reason = 'unique' THEN 'matched'
            WHEN reason IN ('shared', 'conflict', 'partial') THEN 'ambiguous'
            ELSE 'unmatched' END AS status,
       -- Only read an owner from a singleton set. Never break ties by ID.
       CASE WHEN reason = 'unique' THEN
           CASE WHEN emails = 1 THEN email_owner ELSE phone_owner END
       END AS member,
       reason, emails, phones, pairs
FROM rules;
