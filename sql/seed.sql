-- Fictional books and members for the local demonstration.
INSERT INTO books (title, isbn) VALUES
    ('The Harbor Atlas', '9780000000019'),
    ('A Field Guide to City Trees', '9780000000026'),
    ('Night Trains', '9780000000033'),
    ('A History of Maps', '9780000000040'),
    ('The Quiet Orchard', '9780000000057');

INSERT INTO authors (name) VALUES
    ('Mina Ellis'), ('Rafael Moreno'), ('Alice Park'), ('Jonah Bell'), ('Eve Rowan');

INSERT INTO book_authors (book_id, author_id)
SELECT b.book_id, a.author_id
FROM (VALUES
    ('9780000000019', 'Mina Ellis'),
    ('9780000000026', 'Rafael Moreno'),
    ('9780000000026', 'Alice Park'),
    ('9780000000033', 'Jonah Bell'),
    ('9780000000040', 'Mina Ellis'),
    ('9780000000057', 'Eve Rowan')
) AS links (isbn, author_name)
JOIN books AS b ON b.isbn = links.isbn
JOIN authors AS a ON a.name = links.author_name;

INSERT INTO book_copies (book_id, barcode)
SELECT b.book_id, copies.barcode
FROM (VALUES
    ('9780000000019', 'B-0001'),
    ('9780000000019', 'B-0002'),
    ('9780000000026', 'B-0003'),
    ('9780000000026', 'B-0004'),
    ('9780000000033', 'B-0005'),
    ('9780000000040', 'B-0006'),
    ('9780000000057', 'B-0007')
) AS copies (isbn, barcode)
JOIN books AS b ON b.isbn = copies.isbn;

INSERT INTO members (name, email) VALUES
    ('Avery Chen', 'avery.chen@example.com'),
    ('Jordan Lee', 'jordan.lee@example.com'),
    ('Riley Patel', 'riley.patel@example.com');

INSERT INTO loans (copy_id, member_id, checkout_date, due_date, return_date)
SELECT c.copy_id, m.member_id,
       CURRENT_DATE - data.checkout_days_ago,
       CURRENT_DATE - data.checkout_days_ago + 14,
       CURRENT_DATE - data.return_days_ago
FROM (VALUES
    ('B-0002', 'avery.chen@example.com', 24, NULL::integer),
    ('B-0005', 'jordan.lee@example.com', 5, NULL),
    ('B-0003', 'riley.patel@example.com', 34, 26)
) AS data (barcode, email, checkout_days_ago, return_days_ago)
JOIN book_copies AS c ON c.barcode = data.barcode
JOIN members AS m ON m.email = data.email;
