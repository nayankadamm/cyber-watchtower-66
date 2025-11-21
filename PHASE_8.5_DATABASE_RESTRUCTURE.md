# 🗄️ Phase 8.5: Database Restructuring

## 📋 Overview
Restructure database from JSON blob storage to normalized relational tables for better query performance, reporting capabilities, and scalability.

---

## 🎯 Goals
- Move from single JSON result column to multiple specialized tables
- Create common vulnerabilities table shared across all tools
- Create tool-specific tables (nmap_results, sqlmap_results, etc.)
- Enable efficient SQL queries without JSON parsing
- Support advanced reporting and analytics

---

## 📊 New Database Schema

### Tables to Create:

**1. vulnerabilities** (Common table for all tools)
- Stores all discovered vulnerabilities
- Links to scan_id and user_id
- Fields: severity, title, description, port, service, product, version, cve_id, recommendation

**2. nmap_results** (Nmap-specific data)
- Stores Nmap scan summary
- Links to scan_id (one-to-one)
- Fields: total_ports_scanned, open_ports, closed_ports, filtered_ports, host_status, os_detection

**3. sqlmap_results** (For future SQLMap integration)
- Stores SQL injection test results
- Links to scan_id (one-to-one)
- Fields: database_type, injection_type, vulnerable_parameters

**4. nikto_results** (For future Nikto integration)
- Stores web server scan results
- Links to scan_id (one-to-one)
- Fields: server_info, vulnerabilities_count, scan_details

**5. scans table** (Modified)
- Keep metadata only
- Remove result column eventually
- Add relationships to new tables

---

## 🔧 Implementation Steps

### Step 1: Design New Schema
- Review current JSON structure
- Map fields to new tables
- Design foreign key relationships
- Plan indexes for performance
- Document table structures

### Step 2: Create New Model Files
- Create vulnerability.py model
- Create nmap_result.py model
- Create sqlmap_result.py model (placeholder)
- Create nikto_result.py model (placeholder)
- Add proper foreign keys and indexes

### Step 3: Update Scan Model
- Add SQLAlchemy relationships
- Define cascading delete rules
- Keep result column temporarily
- Add back_populates references

### Step 4: Create Database Migration
- Generate Alembic migration
- Review SQL statements
- Test on development database
- Verify constraints and indexes
- Rollback plan if needed

### Step 5: Update Celery Scan Task
- Parse results into normalized format
- Save to nmap_results table
- Loop through vulnerabilities array
- Save each vulnerability separately
- Link all with scan_id
- Add error handling

### Step 6: Create New API Endpoints
- GET /scans/{id}/vulnerabilities - List all vulnerabilities
- GET /scans/{id}/vulnerabilities?severity=high - Filter by severity
- GET /dashboard/vulnerability-summary - Aggregate stats
- GET /vulnerabilities - Global vulnerability search
- Add pagination support

### Step 7: Update Existing Endpoints
- Modify GET /scans/{id} to include relationships
- Add vulnerability counts to scan list
- Support filtering by severity, service, port
- Optimize with eager loading
- Add response schemas

### Step 8: Create Dashboard Queries
- Vulnerability count by severity
- Top vulnerable services
- Scan history trends
- User statistics
- Time-based analysis
- Comparison reports

### Step 9: Migrate Existing Data
- Write migration script
- Parse old JSON results
- Extract and save vulnerabilities
- Verify data integrity
- Test with sample data
- Create rollback script

### Step 10: Testing
- Unit tests for models
- Integration tests for endpoints
- Performance tests for queries
- Load test with many scans
- Verify all relationships work

### Step 11: Clean Up
- Remove result column from scans
- Update all code references
- Remove old JSON parsing logic
- Update API documentation
- Deploy to production

---

## ✅ Benefits

### Query Performance
- Direct SQL queries (no JSON parsing)
- Proper database indexes
- Efficient JOIN operations
- Fast aggregations
- Smaller query results

### Reporting Capabilities
- Generate trend reports over time
- Compare targets side-by-side
- Export by vulnerability type
- Create executive summaries
- Build custom dashboards
- Real-time analytics

### Scalability
- Easy to add new scanner types
- Each tool has dedicated table
- No schema changes for new tools
- Clean separation of concerns
- Supports millions of records

### Developer Experience
- Type-safe models
- Clear relationships
- Easy to understand
- Better IDE support
- Simpler debugging

---

## 📈 Performance Improvements

### Before (JSON Storage):
- Parse entire JSON to find one field
- No indexes on vulnerability fields
- Heavy memory usage
- Slow aggregations

### After (Normalized Tables):
- Direct field access
- Indexed columns (severity, service, port)
- Efficient memory usage
- Fast COUNT/GROUP BY queries

---

## 🔍 Example Queries Enabled

```
Find all high severity vulnerabilities across all scans
Count vulnerabilities per service
Get all SSH-related findings
Show vulnerability trends by month
Compare scan results between dates
Find scans with specific CVE
List most vulnerable targets
Calculate severity distribution
```

---

## 🚀 Migration Strategy

1. **Phase 1:** Create new tables (keep old structure)
2. **Phase 2:** Dual-write (save to both old and new)
3. **Phase 3:** Migrate existing data
4. **Phase 4:** Switch reads to new tables
5. **Phase 5:** Remove old result column

This allows rollback at any point!

---

## ⚠️ Important Notes

- Keep result column during migration for safety
- Test thoroughly before removing old structure
- Backup database before major changes
- Monitor performance after deployment
- Plan for data migration time with large databases

---

## 📝 Success Criteria

- [ ] All new tables created successfully
- [ ] Models load without errors
- [ ] Relationships work correctly
- [ ] New scans save to normalized tables
- [ ] Old scans migrated successfully
- [ ] API endpoints return correct data
- [ ] Dashboard queries run fast (<100ms)
- [ ] Frontend displays structured data
- [ ] No data loss during migration
- [ ] Performance improved vs JSON
