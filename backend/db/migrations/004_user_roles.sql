CREATE TABLE IF NOT EXISTS app_users_roles (
    email VARCHAR(255) PRIMARY KEY,
    role VARCHAR(32) NOT NULL CHECK (role IN ('superadmin', 'ingesta', 'contador')),
    display_name VARCHAR(120),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO app_users_roles (email, role, display_name) VALUES
    ('andyjossu@gmail.com', 'superadmin', 'Andrés Caiza (Superadmin)'),
    ('superadmin@taxconfe.pe', 'superadmin', 'Superadmin Tax Con Fe'),
    ('ingesta1@taxconfe.pe', 'ingesta', 'Admin Ingesta 1'),
    ('ingesta2@taxconfe.pe', 'ingesta', 'Admin Ingesta 2'),
    ('ingesta3@taxconfe.pe', 'ingesta', 'Admin Ingesta 3')
ON CONFLICT (email) DO UPDATE SET
    role = EXCLUDED.role,
    display_name = EXCLUDED.display_name;

ALTER TABLE app_users_roles DISABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE app_users_roles TO anon, authenticated, service_role;
