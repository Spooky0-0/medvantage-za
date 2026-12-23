-- Production PostgreSQL 16 Row-Level Security (RLS) Template for MedVantage ZA
-- Enforces strict POPIA client/practice data isolation across multi-tenant & billing bureau deployments.
-- Run after initial schema creation/migration when deploying to PostgreSQL (e.g. AWS af-south-1 Cape Town).

-- Example application session setup per request:
--   SET LOCAL app.current_tenant_id = '<tenant-uuid>';

DO $$
DECLARE
    tbl TEXT;
    tenant_tables TEXT[] := ARRAY[
        'practices', 'branches', 'users', 'providers', 'tenant_modules',
        'tenant_specialty_packs', 'audit_logs', 'patients', 'patient_medical_aids',
        'appointments', 'clinical_encounters', 'clinical_addenda', 'invoices',
        'invoice_lines', 'edi_claims', 'payments', 'bank_transactions',
        'inventory_items', 'stock_batches', 'stock_movements',
        'procedure_consumables', 'operating_expenses', 'budget_targets',
        'leakage_exceptions', 'debtor_followups', 'saved_reports',
        'standalone_import_jobs'
    ];
BEGIN
    FOREACH tbl IN ARRAY tenant_tables LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_policy ON %I;', tbl);
        EXECUTE format(
            'CREATE POLICY tenant_isolation_policy ON %I USING (tenant_id = current_setting(''app.current_tenant_id'', true));',
            tbl
        );
    END LOOP;
END $$;
