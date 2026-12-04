from incident_tools import verify_incident
from remediation_tools import (
    request_remediation,
    approve_remediation,
    execute_remediation,
)


print("\n1. Health before remediation")

before = verify_incident("INC-001")

print(before)


print("\n2. Request remediation")

request = request_remediation(
    "INC-001",
    "restart_application"
)

approval_id = request["approval_id"]


print("\n3. Approve remediation")

approve_remediation(approval_id, True)


print("\n4. Execute remediation")

result = execute_remediation(approval_id)

print(result)


print("\n5. Verify application recovery")

after = verify_incident("INC-001")

print(after)


assert before["verification"] == "FAILED"
assert result["status"] == "EXECUTED"
assert after["verification"] == "PASSED"

print("\nSUCCESS: Simulated application recovery verified!")