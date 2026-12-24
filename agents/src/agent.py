from langgraph.graph import StateGraph,START,END
from nodes.graph_investigator import graph_investigator
from nodes.behavioral_analyst import behavioral_analyst
from nodes.historical_investigator import historical_investigator
from utils.state import InvestigationState



builder = StateGraph(InvestigationState)

builder.add_node("graph_investigator",graph_investigator)
builder.add_node("behavioral_analyst",behavioral_analyst)
builder.add_node("historical_investigator",historical_investigator)

builder.add_edge(START,"graph_investigator")
builder.add_edge(START,"behavioral_analyst")
builder.add_edge("graph_investigator",END)
builder.add_edge("behavioral_analyst",END)
builder.add_edge("historical_investigator",END)



graph = builder.compile()



# Just to test
result = graph.invoke({
    "investigation_id": "test-1",
    "target_tx_id": 110,
    "findings": [],
    "evidence_refs": [],
})


print(result)