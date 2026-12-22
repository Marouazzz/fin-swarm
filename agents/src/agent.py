from langgraph.graph import StateGraph,START,END
from nodes.graph_investigator import graph_investigator
from utils.state import InvestigationState



builder = StateGraph(InvestigationState)

builder.add_node("graph_investigator",graph_investigator)


builder.add_edge(START,"graph_investigator")
builder.add_edge("graph_investigator",END)



graph = builder.compile()



# Just to test
result = graph.invoke({
    "investigation_id": "test-1",
    "target_tx_id": 1,
    "findings": [],
    "evidence_refs": [],
})
print(result)