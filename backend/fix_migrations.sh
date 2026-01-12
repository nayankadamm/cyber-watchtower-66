#!/bin/bash
cd ~/cyber-watchtower-66/backend/alembic/versions

# Fix a3950a0caff1 (sqlmap_results) - should depend on scans
sed -i "s/down_revision: Union\[str, None\] = None/down_revision: Union[str, None] = 'd2b469276391'/" a3950a0caff1_add_sqlmap_results_table.py

# Fix other migrations to chain properly
sed -i "s/down_revision: Union\[str, None\] = None/down_revision: Union[str, None] = 'a3950a0caff1'/" 9f791bd4b571_add_container_id_and_result_to_scans.py
sed -i "s/down_revision: Union\[str, None\] = None/down_revision: Union[str, None] = '9f791bd4b571'/" 76746df905f2_remove_result_column_from_scans_table.py
sed -i "s/down_revision: Union\[str, None\] = None/down_revision: Union[str, None] = '76746df905f2'/" d25ab17ed946_add_vulnerabilities_and_scanner_result_.py
sed -i "s/down_revision: Union\[str, None\] = None/down_revision: Union[str, None] = 'd25ab17ed946'/" a0caa8de4d2b_merge_users_and_scans_migrations.py

echo "Migrations fixed!"
