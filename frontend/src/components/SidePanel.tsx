import { Dialog, type DialogProps } from './Dialog';
import styles from './SidePanel.module.css';

type SidePanelProps = Omit<DialogProps, 'className'>;

export function SidePanel(props: SidePanelProps) {
  return <Dialog {...props} className={styles.panel} />;
}
