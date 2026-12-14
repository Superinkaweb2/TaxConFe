ALTER TABLE app_users_roles
DROP CONSTRAINT IF EXISTS app_users_roles_role_check;

ALTER TABLE app_users_roles
ADD CONSTRAINT app_users_roles_role_check
CHECK (role IN ('superadmin', 'supervisor', 'ingesta', 'contador'));

INSERT INTO app_users_roles (email, role, display_name) VALUES
    ('supervisor@taxconfe.pe', 'supervisor', 'Supervisor Tributario')
ON CONFLICT (email) DO UPDATE SET
    role = EXCLUDED.role,
    display_name = EXCLUDED.display_name;
