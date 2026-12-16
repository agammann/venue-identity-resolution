CREATE TABLE profile (
    member TEXT PRIMARY KEY NOT NULL CHECK (member <> ''),
    email TEXT, phone TEXT
);
CREATE INDEX by_email ON profile(email);
CREATE INDEX by_phone ON profile(phone);

CREATE TABLE guest (
    source TEXT NOT NULL CHECK (source <> ''),
    guest TEXT NOT NULL CHECK (guest <> ''),
    email TEXT, phone TEXT, invalid INTEGER NOT NULL,
    PRIMARY KEY (source, guest)
);

CREATE VIEW decisions AS
WITH evidence AS (
    SELECT g.*,
           count(*) FILTER (WHERE g.email = p.email) AS emails,
           count(*) FILTER (WHERE g.phone = p.phone) AS phones,
           count(*) FILTER (WHERE g.email = p.email AND g.phone = p.phone) AS pairs,
           max(p.member) FILTER (WHERE g.email = p.email) AS email_owner,
           max(p.member) FILTER (WHERE g.phone = p.phone) AS phone_owner
    FROM guest g LEFT JOIN profile p
      ON g.email = p.email OR g.phone = p.phone
    GROUP BY g.source, g.guest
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
