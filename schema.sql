CREATE TABLE customers(id int PRIMARY KEY, name text NOT NULL, dnc boolean DEFAULT false);
CREATE TABLE technicians(id int PRIMARY KEY, name text NOT NULL);
CREATE TABLE visits(
 id int PRIMARY KEY, customer int UNIQUE REFERENCES customers NOT NULL,
 appliance text NOT NULL, status text NOT NULL, attempts int DEFAULT 0,
 details jsonb DEFAULT '{}', reason text DEFAULT 'Pending customer response');
CREATE TABLE waiting(
 visit int PRIMARY KEY REFERENCES visits, preferred int CHECK(preferred IN (9,11,14,16)),
 offered_by int REFERENCES technicians);
CREATE TABLE schedule(
 day date, tech int REFERENCES technicians, slot int CHECK(slot IN (9,11,14,16)),
 visit int UNIQUE NOT NULL REFERENCES visits, PRIMARY KEY(day,tech,slot));
CREATE TABLE responses(
 event uuid PRIMARY KEY, visit int NOT NULL REFERENCES visits,
 at timestamptz DEFAULT clock_timestamp(), reply text NOT NULL, result jsonb NOT NULL);
ALTER TABLE visits ADD COLUMN consent boolean DEFAULT false;
