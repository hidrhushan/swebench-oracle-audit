import pandas as pd
rows=[
("astropy__astropy-7166","beyond_issue","Issue asks for properties; failing test requires a non-property custom data descriptor to inherit its class docstring, which the reference fix's isdatadescriptor check happens to cover."),
("django__django-13410","contradicts_issue","Issue proposes catching OSError and returning False; both agents did exactly that. Failing tests require unexpected OSErrors to propagate, as only the reference fix (BlockingIOError) does."),
("django__django-16527","contradicts_issue","Issue proposes adding has_add_permission next to has_change_permission; agents did so. Failing test requires add+view without change to show the button, which needs the reference fix's replacement."),
("scikit-learn__scikit-learn-12682","reference_api","Failing tests call dict_learning(method_max_iter=...), a parameter name introduced by the reference fix; the issue only asks SparseCoder to expose max_iter."),
("pydata__xarray-3095","reference_internals","Failing tests exercise PandasIndexAdapter internals (dtype argument, BasicIndexer unpacking, copy identity) rather than the user-visible copy behaviour in the issue."),
("sphinx-doc__sphinx-8593","reference_internals","Failing test requires a deprecation warning from importer.get_module_members, a refactor in the reference fix that the issue (':meta public:' on variables) does not mention."),
("sympy__sympy-11618","issue_required","Failing test checks distance between points of different dimension in both orders with symbolic coordinates: the behaviour the issue reports as wrong."),
("matplotlib__matplotlib-25775","reference_internals","Failing tests pin the Cairo GraphicsContext getter's return value and when the default is read from rcParams, details of the reference implementation beyond the requested Text get/set_antialiased."),
("django__django-11276","beyond_issue","Issue asks to delegate escape() to html.escape; failing test checks urlize handling of a hex entity, a side effect of the reference fix's use of html.unescape."),
("pytest-dev__pytest-5787","inconclusive_env","Our re-run could not reinstall the package (no PyPI access in the container), so the failing tests could not be read."),
]
adj=pd.DataFrame(rows,columns=["instance_id","category","reason"])
v=pd.read_csv("results/verdicts_final.csv")
pl=v[v.orig==1]
g=pl.groupby("instance_id").agg(plausible=("orig","size"),abs_rejected=("abs_pub",lambda s:int((s==0).sum())))
adj=adj.merge(g,on="instance_id",how="left")
adj.to_csv("results/adjudication.csv",index=False)
print(adj[["instance_id","category","plausible","abs_rejected"]].to_string())
print("total ABS rejections all:", int((pl.abs_pub==0).sum()))
print(adj.groupby("category").abs_rejected.sum())
