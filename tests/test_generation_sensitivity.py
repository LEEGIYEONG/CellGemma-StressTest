from cellgemma_stresstest.generation_sensitivity import prefix_tokens
import pytest


def test_nested_budget_retains_stop_only_if_observed():
    tokens=[10,20,30,99,40]
    assert prefix_tokens(tokens,2,{99})==([10,20],False)
    assert prefix_tokens(tokens,4,{99})==([10,20,30,99],True)
    assert prefix_tokens(tokens,8,{99})==([10,20,30,99],True)
    assert tokens==[10,20,30,99,40]


def test_short_unterminated_sequence_is_not_complete():
    assert prefix_tokens([10,20],8192,{99})==([10,20],False)
    assert prefix_tokens([],2048,{99})==([],False)
    with pytest.raises(ValueError):prefix_tokens([10],0,{99})
