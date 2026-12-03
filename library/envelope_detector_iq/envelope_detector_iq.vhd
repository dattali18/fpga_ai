-- envelope_detector_iq.vhd
-- AXI4-Stream complex IQ envelope (magnitude) detector using multiplier-free
-- alpha-max-plus-beta-min approximation: alpha = 1, beta = 3/8.
--
-- Contract: workspaces/envelope_detector_iq/spec/spec_ir.json
--   Input packing : s_axis_iq_tdata(2*IQ_WIDTH-1 downto IQ_WIDTH) = Q (signed)
--                   s_axis_iq_tdata(IQ_WIDTH-1 downto 0)            = I (signed)
--   Approximation : |z| ~= max(|I|, |Q|) + ((min(|I|, |Q|) + 2*min(|I|, |Q|)) >> 3)
--                   with unsigned saturation to OUT_WIDTH bits.
--   Clock / Reset : aclk, aresetn (active-low, synchronous)
--   Temporal      : II = 1, latency = 2 cycles (<= 4), pipeline-aligned TLAST.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity envelope_detector_iq is
  generic (
    IQ_WIDTH  : positive := 16;
    OUT_WIDTH : positive := 16
  );
  port (
    aclk              : in  std_logic;
    aresetn           : in  std_logic;
    s_axis_iq_tvalid  : in  std_logic;
    s_axis_iq_tready  : out std_logic;
    s_axis_iq_tdata   : in  std_logic_vector(2 * IQ_WIDTH - 1 downto 0);
    s_axis_iq_tlast   : in  std_logic;
    m_axis_env_tvalid : out std_logic;
    m_axis_env_tready : in  std_logic;
    m_axis_env_tdata  : out std_logic_vector(OUT_WIDTH - 1 downto 0);
    m_axis_env_tlast  : out std_logic
  );
end entity envelope_detector_iq;

architecture rtl of envelope_detector_iq is

  -- Internal width for |I|, |Q| avoids signed abs(-2^(W-1)) overflow.
  constant C_MAG_W : positive := IQ_WIDTH + 1;
  -- Sum width accommodates max + 3/8 * min without intermediate wrap.
  constant C_SUM_W : positive := IQ_WIDTH + 3;

  -- Stage 1 registers: absolute value ordering + framing
  signal r_s1_valid : std_logic := '0';
  signal r_s1_tlast : std_logic := '0';
  signal r_s1_max   : unsigned(C_MAG_W - 1 downto 0) := (others => '0');
  signal r_s1_min   : unsigned(C_MAG_W - 1 downto 0) := (others => '0');

  -- Stage 2 registers: output magnitude + framing
  signal r_s2_valid : std_logic := '0';
  signal r_s2_tlast : std_logic := '0';
  signal r_s2_data  : std_logic_vector(OUT_WIDTH - 1 downto 0) := (others => '0');

  signal s2_advance : std_logic;
  signal s1_advance : std_logic;

  function abs_wide(v : signed) return unsigned is
    variable v_ext : signed(v'length downto 0);
  begin
    v_ext := resize(v, v'length + 1);
    if v_ext < 0 then
      return unsigned(-v_ext);
    end if;
    return unsigned(v_ext);
  end function abs_wide;

  function sat_unsigned(val : unsigned; out_w : positive) return std_logic_vector is
    variable res : std_logic_vector(out_w - 1 downto 0);
  begin
    if val'length > out_w then
      -- Check if any bit above out_w - 1 is set.
      for idx in out_w to val'length - 1 loop
        if val(idx) = '1' then
          res := (others => '1');
          return res;
        end if;
      end loop;
    end if;
    res := std_logic_vector(resize(val, out_w));
    return res;
  end function sat_unsigned;

begin

  s2_advance <= (not r_s2_valid) or m_axis_env_tready;
  s1_advance <= (not r_s1_valid) or s2_advance;

  s_axis_iq_tready  <= aresetn and s1_advance;
  m_axis_env_tvalid <= r_s2_valid;
  m_axis_env_tdata  <= r_s2_data;
  m_axis_env_tlast  <= r_s2_tlast;

  p_pipe : process (aclk) is
    variable v_i_in   : signed(IQ_WIDTH - 1 downto 0);
    variable v_q_in   : signed(IQ_WIDTH - 1 downto 0);
    variable v_abs_i  : unsigned(C_MAG_W - 1 downto 0);
    variable v_abs_q  : unsigned(C_MAG_W - 1 downto 0);
    variable v_min3   : unsigned(C_SUM_W - 1 downto 0);
    variable v_beta   : unsigned(C_SUM_W - 1 downto 0);
    variable v_approx : unsigned(C_SUM_W - 1 downto 0);
  begin
    if rising_edge(aclk) then
      if aresetn = '0' then
        r_s1_valid <= '0';
        r_s1_tlast <= '0';
        r_s1_max   <= (others => '0');
        r_s1_min   <= (others => '0');
        r_s2_valid <= '0';
        r_s2_tlast <= '0';
        r_s2_data  <= (others => '0');
      else
        -- Stage 2 update
        if s2_advance = '1' then
          r_s2_valid <= r_s1_valid;
          r_s2_tlast <= r_s1_tlast;
          if r_s1_valid = '1' then
            -- Multiplier-free 3/8 * min = (min + 2*min) >> 3
            v_min3   := resize(r_s1_min, C_SUM_W) + shift_left(resize(r_s1_min, C_SUM_W), 1);
            v_beta   := shift_right(v_min3, 3);
            v_approx := resize(r_s1_max, C_SUM_W) + v_beta;
            r_s2_data <= sat_unsigned(v_approx, OUT_WIDTH);
          end if;
        end if;

        -- Stage 1 update
        if s1_advance = '1' then
          r_s1_valid <= s_axis_iq_tvalid;
          r_s1_tlast <= s_axis_iq_tlast;
          if s_axis_iq_tvalid = '1' then
            v_i_in  := signed(s_axis_iq_tdata(IQ_WIDTH - 1 downto 0));
            v_q_in  := signed(s_axis_iq_tdata(2 * IQ_WIDTH - 1 downto IQ_WIDTH));
            v_abs_i := abs_wide(v_i_in);
            v_abs_q := abs_wide(v_q_in);
            if v_abs_i >= v_abs_q then
              r_s1_max <= v_abs_i;
              r_s1_min <= v_abs_q;
            else
              r_s1_max <= v_abs_q;
              r_s1_min <= v_abs_i;
            end if;
          end if;
        end if;
      end if;
    end if;
  end process p_pipe;

end architecture rtl;
