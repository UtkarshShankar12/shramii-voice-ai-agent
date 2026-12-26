SELECT t.name AS technician,s.slot,v.id,c.name,v.appliance,v.status,v.reason
FROM schedule s JOIN technicians t ON t.id=s.tech
JOIN visits v ON v.id=s.visit JOIN customers c ON c.id=v.customer
WHERE s.day=(now() AT TIME ZONE 'Asia/Kolkata')::date+1
ORDER BY t.name,s.slot;
