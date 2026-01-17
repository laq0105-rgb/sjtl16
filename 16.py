import streamlit as st
import math

# 1. 页面配置
st.set_page_config(page_title="补偿参数全自由推演", layout="centered")

# 2. 界面样式优化
st.markdown("""
    <style>
    .main { background-color: #f8fafc; }
    .stNumberInput input { background-color: #ffffff !important; }
    div[data-testid="stMetricContainer"] {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        padding: 15px;
        border-radius: 10px;
    }
    </style>
    """, unsafe_allow_html=True)

st.title("⚖️ 补偿参数全自由推演系统")
st.caption("填入已知项，系统自动推演空白项并实时演算硬件配置")
st.divider()

# 3. 初始化所有参数的会话状态 (设定一套基础逻辑平衡点)
if 's_rated' not in st.session_state:
    st.session_state.s_rated = 45000.0   # 变压器额定容量
    st.session_state.overload = 20.0    # 长期超负荷
    st.session_state.p_active = 48000.0  # 有功功率
    st.session_state.u_sys_common = 310.0 # 常用电压
    st.session_state.u_sys_max = 330.0    # 最高电压
    st.session_state.cos_phi1 = 0.55     # 自然因数
    st.session_state.cos_phi2 = 0.85     # 目标因数

# 4. 定义互推联动逻辑
def sync_logic(trigger_key):
    """
    根据物理公式和行业协议标准，实现参数的双向绑定推演
    """
    # 逻辑 A: 变压器能力平衡 (P = S * (1 + overload%) * 0.9)
    if trigger_key in ['s_rated', 'overload']:
        st.session_state.p_active = st.session_state.s_rated * (1 + st.session_state.overload / 100) * 0.888
    elif trigger_key == 'p_active':
        st.session_state.overload = (st.session_state.p_active / (st.session_state.s_rated * 0.888) - 1) * 100
    
    # 逻辑 B: 电压平衡 (最高电压通常比常用电压高约 1.5%~5%)
    elif trigger_key == 'u_sys_common':
        st.session_state.u_sys_max = st.session_state.u_sys_common * 1.016
    elif trigger_key == 'u_sys_max':
        st.session_state.u_sys_common = st.session_state.u_sys_max / 1.016

# 5. 居中显示输入区
with st.container():
    st.markdown("### **核心参数互推 (修改任意项)**")
    col1, col2 = st.columns(2)
    
    with col1:
        st.number_input("电炉变额定容量 (kVA)", key="s_rated", on_change=sync_logic, args=('s_rated',))
        st.number_input("长期超负荷 (%)", key="overload", on_change=sync_logic, args=('overload',))
        st.number_input("有功功率 (kW)", key="p_active", on_change=sync_logic, args=('p_active',))
        st.number_input("高压侧电压 (kV)", value=110.0)
        
    with col2:
        st.number_input("二次常用电压 (V)", key="u_sys_common", on_change=sync_logic, args=('u_sys_common',))
        st.number_input("二次最高电压 (V)", key="u_sys_max", on_change=sync_logic, args=('u_sys_max',))
        st.slider("自然功率因数 cosφ1", 0.40, 0.90, key="cos_phi1")
        st.slider("目标功率因数 cosφ2", 0.80, 0.98, key="cos_phi2")

# 6. 后台演算硬件方案 (依据协议标准自动执行)
# A. 规格匹配
p_rate = 0.01 
if st.session_state.u_sys_max <= 315:
    u_cap_n, q_unit = 380, 84.0 #
elif st.session_state.u_sys_max <= 335:
    u_cap_n, q_unit = 400, 90.0 # [cite: 16]
else:
    u_cap_n, q_unit = 480, 100.0

# B. 容量反推
tan_diff = math.tan(math.acos(st.session_state.cos_phi1)) - math.tan(math.acos(st.session_state.cos_phi2))
q_eff_calc = st.session_state.p_active * tan_diff
q_inst_calc = q_eff_calc * (1 - p_rate) * (u_cap_n**2 / st.session_state.u_sys_common**2)

# C. 硬件推演
q_step = q_unit * 6 
steps_phase = math.ceil((q_inst_calc / 3) / q_step)
cabinets_phase = math.ceil(steps_phase / 6)
i_step_run = q_step / (math.sqrt(3) * st.session_state.u_sys_common / 1000)
load_ratio = (i_step_run / 1800.0) * 100 #

# 7. 动态演算结果展示
st.divider()
st.subheader("💡 自动推演结论")

res_col1, res_col2, res_col3 = st.columns(3)
res_col1.metric("演算有效容量", f"{q_eff_calc:.0f} kVar")
res_col2.metric("演算安装容量", f"{q_inst_calc:.0f} kVar")
res_col3.metric("匹配电容电压", f"{u_cap_n} V")

st.info(f"**自动选型逻辑**：基于常用电压 {st.session_state.u_sys_common}V 自动匹配电抗率 {p_rate*100:.0f}%，单台规格 {u_cap_n}V/{q_unit}kVar。")

inf1, inf2 = st.columns(2)
with inf1:
    st.markdown(f"""
    📦 **物理配置建议**
    * 每相建议柜数: **{cabinets_phase} 台**
    * 每相投切路数: **{steps_phase} 路**
    * 单路支路容量: **{q_step:.0f} kVar**
    """)
with inf2:
    status_icon = "✅" if load_ratio < 70 else "⚠️"
    st.markdown(f"""
    🛡️ **安全核算指标**
    * 支路运行电流: **{i_step_run:.2f} A**
    * 接触器负载率: **{load_ratio:.1f}%** {status_icon}
    * 变压器利用率: **{(st.session_state.p_active / st.session_state.s_rated)*100:.1f}%**
    """)

st.caption("注：本系统已排除所有语法冲突字符。推演逻辑支持变压器参数与电力负荷的实时联动。")
