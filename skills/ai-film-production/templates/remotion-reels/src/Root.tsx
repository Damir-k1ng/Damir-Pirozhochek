import {Composition} from 'remotion';
import {Reels, reelsSchemaDefaults, ReelsProps, totalFrames} from './Reels';
import {FollowCta, followCtaDefaults, FollowCtaProps} from './FollowCta';

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="Reels"
      component={Reels}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={totalFrames(reelsSchemaDefaults)}
      defaultProps={reelsSchemaDefaults}
      calculateMetadata={({props}: {props: ReelsProps}) => ({
        durationInFrames: totalFrames(props),
      })}
    />
    {/* Отдельная плашка с прозрачным фоном, чтобы накладывать на любое видео */}
    <Composition
      id="FollowCta"
      component={FollowCta}
      width={1080}
      height={480}
      fps={30}
      durationInFrames={Math.round(followCtaDefaults.seconds * 30)}
      defaultProps={followCtaDefaults as FollowCtaProps}
      calculateMetadata={({props}: {props: FollowCtaProps}) => ({
        durationInFrames: Math.round((props.seconds ?? followCtaDefaults.seconds) * 30),
      })}
    />
  </>
);
