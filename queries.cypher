// Choose the college_msg subgraph and run each query separately.
MATCH (u:User) RETURN count(u) AS users;

CALL db.getVertexSchema('User');

CALL db.getEdgeSchema('MESSAGED');

MATCH (:User)-[r:MESSAGED]->(:User)
RETURN count(r) AS edges, sum(r.count) AS messages;

CALL algo.pagerank(124) YIELD node,pr
RETURN node.id AS id,pr AS score ORDER BY score DESC,id ASC LIMIT 10;

MATCH (u:User)
RETURN u.id AS id,u.pagerank AS score ORDER BY score DESC,id ASC LIMIT 10;

MATCH (u:User)
WHERE u.embedding IS NOT NULL AND u.embedding <> ''
RETURN count(u) AS embedded;

MATCH (u:User {id:32}) RETURN u.embedding AS embedding;

MATCH (u:User {id:32})-[r:MESSAGED]->(v:User)
RETURN v.id AS contact,r.count AS messages ORDER BY messages DESC,contact ASC LIMIT 5;
