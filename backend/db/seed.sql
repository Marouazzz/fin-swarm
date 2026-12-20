-- Données fictives de départ (les mêmes clients que le mode démo du frontend).

INSERT INTO clients (id, name, account_number, balance, phone_masked) VALUES
  ('C001', 'Salma A.',   '0071 2234 5590', 19240, '+212 6•• •• 47 12'),
  ('C002', 'Karim B.',   '0071 8812 0043',  2110, '+212 6•• •• 90 05'),
  ('C003', 'Youssef E.', '0071 5521 7781',  8730, '+212 6•• •• 12 64'),
  ('C004', 'Nadia I.',   '0071 3390 1128', 12400, '+212 6•• •• 33 81'),
  ('C005', 'Omar T.',    '0071 7745 2201',  5960, '+212 6•• •• 58 20'),
  ('C006', 'Leila M.',   '0071 1102 6634',  3380, '+212 6•• •• 71 49'),
  ('C007', 'Rania K.',   '0071 6618 9902',  4520, '+212 6•• •• 04 37'),
  ('C008', 'Hamza D.',   '0071 2207 4415',  6890, '+212 6•• •• 26 93')
ON CONFLICT (id) DO NOTHING;

INSERT INTO cards (client_id, last4, expiry, holder_name) VALUES
  ('C001', '4821', '09/28', 'SALMA AMRANI'),
  ('C002', '7710', '03/27', 'KARIM BENNANI'),
  ('C003', '1934', '11/29', 'YOUSSEF EL IDRISSI'),
  ('C004', '6652', '05/28', 'NADIA IRAQI'),
  ('C005', '3307', '08/27', 'OMAR TAZI'),
  ('C006', '9045', '01/29', 'LEILA MANSOURI'),
  ('C007', '2286', '07/28', 'RANIA KETTANI'),
  ('C008', '5573', '12/27', 'HAMZA DRISSI')
ON CONFLICT (client_id, last4) DO NOTHING;

INSERT INTO beneficiaries (client_id, beneficiary_id) VALUES
  ('C001', 'C003'), ('C001', 'C004'), ('C002', 'C001'), ('C003', 'C006'), ('C003', 'C004'),
  ('C004', 'C005'), ('C004', 'C001'), ('C005', 'C004'), ('C006', 'C003'), ('C007', 'C008'),
  ('C008', 'C007'), ('C008', 'C003')
ON CONFLICT DO NOTHING;

-- TODO (équipe backend) : générer un historique de transactions (90 jours) pour que
-- l'agent comportemental puisse calculer les profils, et marquer quelques fraudes
-- connues (is_fraud = true) autour de C002 pour l'agent de détection.
